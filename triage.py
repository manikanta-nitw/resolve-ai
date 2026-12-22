"""Offline experiment for unresolved deposits. No ledger access or dependencies."""
import argparse
import math
import random
from dataclasses import dataclass
from statistics import mean

CUTOFF = 60
HORIZON = 180


@dataclass(frozen=True)
class Observation:
    # A provider probe reports failed and slow requests out of ten attempts.
    second: int
    failed: int
    slow: int


def features(probes):
    """Only information that was visible at the decision time."""
    visible = [p for p in probes if 0 <= p.second <= CUTOFF]
    if not visible:
        raise ValueError("No provider evidence available. Defer to review.")
    latest = max(visible, key=lambda p: p.second)
    if min(latest.failed, latest.slow) < 0 or latest.failed + latest.slow > 10:
        raise ValueError("Invalid probe counts")
    return latest.failed / 10, latest.slow / 10


def confirmed_by_horizon(arrival):
    if arrival is not None and arrival <= CUTOFF:
        raise ValueError("Already confirmed at decision time")
    return int(arrival is not None and arrival <= HORIZON)


def simulate(seed, size):
    """Separate synthetic cohort. A hidden provider condition influences both
    probe results and the chance of later confirmation. Neither causes the other.
    """
    rng = random.Random(seed)
    for _ in range(size):
        severity = rng.random()
        failed = slow = 0
        for _ in range(10):
            draw = rng.random()
            if draw < 0.65 * severity:
                failed += 1
            elif draw < 0.65 * severity + 0.45 * (1 - severity):
                slow += 1
        x = features([Observation(55, failed, slow)])
        arrival = rng.randint(61, 180) if rng.random() < 0.9 - 0.8 * severity else None
        yield x, confirmed_by_horizon(arrival)


def probability(weights, x):
    bias, failure, slowdown = weights
    score = bias + failure * x[0] + slowdown * x[1]
    return 1 / (1 + math.exp(-score))


def fit(rows):
    """Logistic regression with shuffled stochastic gradient descent."""
    data = list(rows)
    rng = random.Random(10)
    weights = [0.0, 0.0, 0.0]
    for epoch in range(20):
        rng.shuffle(data)
        rate = 0.1 / (1 + epoch)
        for x, y in data:
            error = probability(weights, x) - y
            for j, value in enumerate((1, *x)):
                weights[j] -= rate * error * value
    return tuple(weights)


def benchmark(seed=42):
    train = list(simulate(seed, 8000))
    test = list(simulate(seed + 1, 2000))
    base = mean(y for _, y in train)
    model = fit(train)
    control = [x for x, _ in test]
    random.Random(7).shuffle(control)
    predictions = {
        "Training prevalence": [base] * len(test),
        "Provider probes": [probability(model, x) for x, _ in test],
        "Shuffled probes": [probability(model, x) for x in control],
    }
    scores = {
        name: mean((p - y) ** 2 for p, (_, y) in zip(values, test, strict=True))
        for name, values in predictions.items()
    }
    return model, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--probe", type=int, nargs=2, metavar=("FAILED", "SLOW"))
    args = parser.parse_args()
    model, scores = benchmark(args.seed)
    print("Synthetic cohort | train 8000 | test 2000 | Brier score (lower is better)")
    for name, score in scores.items():
        print(f"{name:24} {score:.5f}")
    print("Weights (bias, failure, slowdown)", [round(w, 4) for w in model])
    samples = [args.probe] if args.probe else [(1, 4), (7, 1)]
    for failed, slow in samples:
        try:
            x = features([Observation(55, failed, slow)])
        except ValueError as exc:
            parser.error(str(exc))
        print(f"{failed} failed, {slow} slow | P(confirmation by 180s) = {probability(model, x):.1%}")
    print("Read only. Neither prediction authorises a credit.")


if __name__ == "__main__":
    main()
