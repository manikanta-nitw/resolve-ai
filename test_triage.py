import unittest

from triage import Observation, benchmark, confirmed_by_horizon, features, probability


class TriageTest(unittest.TestCase):
    def test_future_evidence_is_invisible(self):
        seen = Observation(60, 1, 4)
        self.assertEqual(features([seen, Observation(61, 10, 0)]), (0.1, 0.4))

    def test_no_evidence(self):
        with self.assertRaises(ValueError):
            features([Observation(61, 0, 0)])

    def test_invalid_counts(self):
        for counts in [(-1, 0), (6, 5)]:
            with self.assertRaises(ValueError):
                features([Observation(30, *counts)])

    def test_boundaries(self):
        with self.assertRaises(ValueError):
            confirmed_by_horizon(60)
        for second, expected in [(61, 1), (180, 1), (181, 0), (None, 0)]:
            self.assertEqual(confirmed_by_horizon(second), expected)

    def test_signal_in_default_simulation(self):
        model, scores = benchmark()
        self.assertLess(scores["Provider probes"], scores["Training prevalence"])
        self.assertLess(scores["Provider probes"], scores["Shuffled probes"])
        self.assertGreater(probability(model, (0.1, 0.4)), probability(model, (0.7, 0.1)))
