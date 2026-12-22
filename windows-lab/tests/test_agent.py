import httpx

BASE_URL = "http://127.0.0.1:8000"

transactions = {
    "AMOUNT_MISMATCH":
        "039ff46b-1942-44cf-89e0-02f06191ee64",

    "DELAYED_CONFIRMATION":
        "003eea09-ac78-4ec5-9639-d8aad650e1f3",

    "DUPLICATE_EVENT":
        "00fa0eb4-5c5f-48d4-8df4-07b82751ab86",

    "MISSING_WEBHOOK":
        "0108cc5d-9351-45da-9a93-a3f1850276c0",

    "NORMAL":
        "001a9a8b-d56f-4350-8c45-9ce267f48ad5",

    "OUT_OF_ORDER":
        "00f3e866-3026-4bb1-b3f1-df2609502a6c"
}

expected = {
    "AMOUNT_MISMATCH": [
        "MANUAL_REVIEW",
        "MANUAL_REVIEW"
    ],

    "DELAYED_CONFIRMATION": [
        "WAIT",
        "PENDING_HUMAN_APPROVAL"
    ],

    "DUPLICATE_EVENT": [
        "DUPLICATE_DETECTED",
        "DUPLICATE_DETECTED"
    ],

    "MISSING_WEBHOOK": [
        "WAIT",
        "ESCALATE"
    ],

    "NORMAL": [
        "PENDING_HUMAN_APPROVAL",
        "PENDING_HUMAN_APPROVAL"
    ],

    "OUT_OF_ORDER": [
        "PENDING_HUMAN_APPROVAL",
        "PENDING_HUMAN_APPROVAL"
    ]
}

telemetry = {
    "latency_ms": 450,
    "failed_checks": 1,
    "retry_count": 1,
    "queue_size": 100,
    "provider_health": 85
}


def run_tests():

    passed = 0
    failed = 0

    print("\n" + "=" * 70)
    print("RESOLVE AI - AUTOMATED INVESTIGATION TESTS")
    print("=" * 70)

    with httpx.Client(timeout=30) as client:

        for index, cutoff in enumerate([60, 180]):

            print(f"\nOBSERVATION TIME: {cutoff} SECONDS")
            print("-" * 70)

            for scenario, transaction_id in transactions.items():

                try:

                    response = client.post(
                        f"{BASE_URL}/investigate/{transaction_id}",
                        params={
                            "cutoff_seconds": cutoff
                        },
                        json=telemetry
                    )

                    response.raise_for_status()

                    result = response.json()["result"]

                    decision = result["decision"]

                    expected_decision = expected[scenario][index]

                    approval_expected = (
                        expected_decision == "PENDING_HUMAN_APPROVAL"
                    )

                    prediction_expected = (
                        cutoff == 60
                        and scenario in [
                            "DELAYED_CONFIRMATION",
                            "MISSING_WEBHOOK"
                        ]
                    )

                    valid = (
                        decision == expected_decision
                        and result["requires_approval"]
                        == approval_expected
                        and bool(result.get("ml_prediction"))
                        == prediction_expected
                    )

                    if valid:

                        passed += 1
                        status = "PASS"

                    else:

                        failed += 1
                        status = "FAIL"

                    print(
                        f"{scenario:<25}"
                        f"{decision:<30}"
                        f"{status}"
                    )

                    if result.get("ml_prediction"):

                        prediction = result["ml_prediction"]

                        print(
                            "  ML Probability:",
                            prediction["confirmation_probability"]
                        )

                        print(
                            "  Recommendation:",
                            prediction["recommendation"]
                        )

                except Exception as error:

                    failed += 1

                    print(
                        f"{scenario}: ERROR - {error}"
                    )

    print("\n" + "=" * 70)
    print("FINAL TEST REPORT")
    print("=" * 70)

    print("Total tests:", passed + failed)
    print("Passed:", passed)
    print("Failed:", failed)

    success_rate = passed / (passed + failed) * 100

    print(f"Test pass rate: {success_rate:.2f}%")

    if failed == 0:

        print("\nALL INVESTIGATION TESTS PASSED")

    else:

        print("\nSOME TESTS FAILED")
        raise SystemExit(1)


if __name__ == "__main__":

    run_tests()