"""Cross-check policy outcomes on 63 synthetic inputs, with no model credentials."""
from time import perf_counter
from statistics import median
from math import ceil
import os
from investigation import fixture, investigate, weights

EXPECTED = {
    "Delayed confirmation": ("Wait","Approval","Approval"),
    "Duplicate event": ("Approval",)*3,
    "Amount mismatch": ("Review",)*3,
    "Missing notification": ("Wait","Wait","Review"),
    "Stale status": ("Approval",)*3,
    "Late conflict": ("Approval","Approval","Review"),
    "Provider pending": ("Review",)*3,
}


def run():
    if os.getenv("RESOLVE_API_KEY"):
        raise RuntimeError("This benchmark is offline. Unset RESOLVE_API_KEY.")
    weights()
    times, mismatches = [], []
    for name, targets in EXPECTED.items():
        for cents in [2, 50000, 10000000]:
            for second, expected in zip((60,130,180),targets,strict=True):
                case = fixture(name,10482,cents)
                case["second"] = second
                start = perf_counter()
                result = investigate(case)
                times.append((perf_counter()-start)*1000)
                if expected != result["action"]:
                    mismatches.append((name,cents,second,expected,result["action"]))
    print("Policy matrix | cases",len(times),"| mismatches",mismatches)
    print(f"Warm graph only | p50 {median(times):.2f} ms | p95 {sorted(times)[ceil(.95*len(times))-1]:.2f} ms")
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
