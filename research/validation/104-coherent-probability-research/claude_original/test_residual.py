"""Tests for residual.py (stdlib unittest only). Not executed in authoring profile."""

import math
import random
import unittest

import residual
from residual import Row, fit

CLASSES3 = ("a", "b", "c")
FEATS = ("x0", "x1")


def make_rows(n, start_ts, gen, horizon=0.5):
    """gen(i) -> (features dict, label). Timestamps unique, labels mature after horizon."""
    rows = []
    for i in range(n):
        feats, label = gen(i)
        ts = float(start_ts + i)
        rows.append(Row(decision_ts=ts, label_mature_ts=ts + horizon, features=feats, label=label))
    return rows


def signal_gen(seed):
    rng = random.Random(seed)

    def gen(_i):
        k = rng.randrange(3)
        return {"x0": 2.0 * k + rng.gauss(0.0, 0.5), "x1": rng.gauss(0.0, 1.0)}, CLASSES3[k]

    return gen


def noise_gen(seed):
    rng = random.Random(seed)

    def gen(_i):
        k = rng.randrange(3)
        return {"x0": rng.gauss(0.0, 1.0), "x1": rng.gauss(0.0, 1.0)}, CLASSES3[k]

    return gen


def signal_splits(seed=101, n=150):
    train = make_rows(n, 0, signal_gen(seed))
    cal = make_rows(n, 1000, signal_gen(seed + 1))
    return train, cal


class ExactPriorFallbackTest(unittest.TestCase):
    def test_constant_features_return_exact_laplace_prior(self):
        train = make_rows(4, 0, lambda i: ({"x0": 5.0}, "a" if i < 3 else "b"))
        cal = make_rows(2, 100, lambda i: ({"x0": 5.0}, ("a", "b")[i]))
        model = fit(train, cal, ("x0",), ("a", "b"))
        self.assertIsNone(model.selected_lambda)
        self.assertTrue(model.is_prior_fallback)
        expected = {"a": (3 + 1.0) / (4 + 2.0), "b": (1 + 1.0) / (4 + 2.0)}
        self.assertEqual(model.prior, expected)
        for x in (5.0, -3.0, 0.0, 1e6):
            self.assertEqual(model.predict_proba({"x0": x}), expected)

    def test_unseen_class_gets_positive_smoothed_prior(self):
        train = make_rows(5, 0, lambda i: ({"x0": 1.0}, "a"))
        cal = make_rows(3, 100, lambda i: ({"x0": 1.0}, "a"))
        model = fit(train, cal, ("x0",), CLASSES3)
        p = model.predict_proba({"x0": 1.0})
        self.assertEqual(p, {"a": 6.0 / 8.0, "b": 1.0 / 8.0, "c": 1.0 / 8.0})

    def test_all_candidates_reported(self):
        train, cal = signal_splits()
        model = fit(train, cal, FEATS, CLASSES3)
        self.assertEqual(set(model.calibration_log_loss), {None, *residual.LAMBDA_GRID})
        best = min(model.calibration_log_loss.values())
        self.assertEqual(model.calibration_log_loss[model.selected_lambda], best)


class PlantedSignalTest(unittest.TestCase):
    def test_signal_is_recovered(self):
        train, cal = signal_splits()
        model = fit(train, cal, FEATS, CLASSES3)
        self.assertIsNotNone(model.selected_lambda)
        self.assertFalse(model.is_prior_fallback)
        prior_loss = model.calibration_log_loss[None]
        sel_loss = model.calibration_log_loss[model.selected_lambda]
        self.assertLess(sel_loss, 0.6 * prior_loss)

        test = make_rows(150, 5000, signal_gen(999))
        correct = 0
        for r in test:
            p = model.predict_proba(r.features)
            if max(p, key=p.get) == r.label:
                correct += 1
        self.assertGreater(correct / len(test), 0.85)

        # Signal lives in x0: its residual weights should dominate x1's.
        w = model.weights
        x0_mag = sum(abs(row[0]) for row in w)
        x1_mag = sum(abs(row[1]) for row in w)
        self.assertGreater(x0_mag, 3.0 * x1_mag)


class NegativeControlTest(unittest.TestCase):
    def test_noise_features_stay_near_prior(self):
        train = make_rows(150, 0, noise_gen(7))
        cal = make_rows(150, 1000, noise_gen(8))
        model = fit(train, cal, FEATS, CLASSES3)
        prior_loss = model.calibration_log_loss[None]
        sel_loss = model.calibration_log_loss[model.selected_lambda]
        self.assertLessEqual(sel_loss, prior_loss)
        self.assertLess(prior_loss - sel_loss, 0.02)
        prior = model.prior
        for r in cal:
            p = model.predict_proba(r.features)
            for c in CLASSES3:
                self.assertLess(abs(p[c] - prior[c]), 0.15)


class ChronologyTest(unittest.TestCase):
    def setUp(self):
        self.train, self.cal = signal_splits(n=30)

    def test_training_label_maturity_overlapping_calibration_rejected(self):
        last = self.train[-1]
        late = Row(last.decision_ts, self.cal[0].decision_ts, last.features, last.label)
        with self.assertRaisesRegex(ValueError, "maturity overlap"):
            fit(self.train[:-1] + [late], self.cal, FEATS, CLASSES3)

    def test_training_maturity_after_calibration_start_rejected(self):
        first = self.train[0]
        late = Row(first.decision_ts, self.cal[-1].decision_ts + 10.0, first.features, first.label)
        with self.assertRaisesRegex(ValueError, "maturity overlap"):
            fit([late] + self.train[1:], self.cal, FEATS, CLASSES3)

    def test_interleaved_decisions_rejected(self):
        c = self.cal[0]
        moved = Row(5.5, 5.6, c.features, c.label)
        with self.assertRaisesRegex(ValueError, "overlapping splits"):
            fit(self.train, [moved] + self.cal[1:], FEATS, CLASSES3)

    def test_duplicate_timestamp_within_split_rejected(self):
        r = self.train[3]
        dup = Row(self.train[4].decision_ts, self.train[4].label_mature_ts, r.features, r.label)
        rows = self.train[:3] + [dup] + self.train[4:]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            fit(rows, self.cal, FEATS, CLASSES3)

    def test_duplicate_timestamp_across_splits_rejected(self):
        c = self.cal[0]
        dup = Row(self.train[-1].decision_ts, self.train[-1].label_mature_ts, c.features, c.label)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            fit(self.train, [dup] + self.cal[1:], FEATS, CLASSES3)

    def test_label_mature_before_decision_rejected(self):
        r = self.train[0]
        bad = Row(r.decision_ts, r.decision_ts - 1.0, r.features, r.label)
        with self.assertRaises(ValueError):
            fit([bad] + self.train[1:], self.cal, FEATS, CLASSES3)

    def test_immature_labels_at_as_of_rejected(self):
        with self.assertRaisesRegex(ValueError, "as_of_ts"):
            fit(self.train, self.cal, FEATS, CLASSES3, as_of_ts=self.cal[-1].decision_ts)
        fit(self.train, self.cal, FEATS, CLASSES3, as_of_ts=self.cal[-1].label_mature_ts)

    def test_empty_split_rejected(self):
        with self.assertRaises(ValueError):
            fit(self.train, [], FEATS, CLASSES3)


class FiniteNormalizedOutputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        train, cal = signal_splits()
        cls.model = fit(train, cal, FEATS, CLASSES3)

    def test_outputs_finite_and_normalized_on_extremes(self):
        b = residual.DEFAULT_FEATURE_BOUND
        for x0 in (-b, -1e3, -1.0, 0.0, 1.0, 1e3, b):
            for x1 in (-b, 0.0, b):
                p = self.model.predict_proba({"x0": x0, "x1": x1})
                self.assertEqual(tuple(p), CLASSES3)
                for v in p.values():
                    self.assertTrue(math.isfinite(v))
                    self.assertGreaterEqual(v, 0.0)
                    self.assertLessEqual(v, 1.0)
                self.assertAlmostEqual(math.fsum(p.values()), 1.0, places=12)

    def test_invalid_inputs_rejected(self):
        bad_inputs = [
            {"x0": float("nan"), "x1": 0.0},
            {"x0": float("inf"), "x1": 0.0},
            {"x0": residual.DEFAULT_FEATURE_BOUND * 2, "x1": 0.0},
            {"x0": True, "x1": 0.0},
            {"x0": "1.0", "x1": 0.0},
            {"x0": 0.0},
            {"x0": 0.0, "x1": 0.0, "label": "a"},
            [0.0, 0.0],
        ]
        for bad in bad_inputs:
            with self.assertRaises(ValueError, msg=repr(bad)):
                self.model.predict_proba(bad)

    def test_row_with_outcome_rejected_at_prediction(self):
        row = Row(1.0, 2.0, {"x0": 0.0, "x1": 0.0}, "a")
        with self.assertRaises(ValueError):
            self.model.predict_proba(row)

    def test_out_of_bound_training_input_rejected(self):
        train, cal = signal_splits(n=20)
        r = train[0]
        bad = Row(r.decision_ts, r.label_mature_ts, {"x0": 1e9, "x1": 0.0}, r.label)
        with self.assertRaises(ValueError):
            fit([bad] + train[1:], cal, FEATS, CLASSES3)

    def test_reserved_feature_name_rejected(self):
        train, cal = signal_splits(n=20)
        with self.assertRaises(ValueError):
            fit(train, cal, ("x0", "label"), CLASSES3)


class DeterminismTest(unittest.TestCase):
    def test_repeat_and_permuted_fits_identical(self):
        train, cal = signal_splits(n=80)
        m1 = fit(train, cal, FEATS, CLASSES3)
        m2 = fit(train, cal, FEATS, CLASSES3)
        perm_train = list(reversed(train))
        perm_cal = cal[1::2] + cal[0::2]
        m3 = fit(perm_train, perm_cal, FEATS, CLASSES3)
        for other in (m2, m3):
            self.assertEqual(m1.selected_lambda, other.selected_lambda)
            self.assertEqual(m1.weights, other.weights)
            self.assertEqual(m1.prior, other.prior)
            self.assertEqual(m1.standardization, other.standardization)
            self.assertEqual(m1.calibration_log_loss, other.calibration_log_loss)
        probe = make_rows(20, 9000, signal_gen(3))
        for r in probe:
            p1 = m1.predict_proba(r.features)
            self.assertEqual(p1, m2.predict_proba(r.features))
            self.assertEqual(p1, m3.predict_proba(r.features))


if __name__ == "__main__":
    unittest.main()
