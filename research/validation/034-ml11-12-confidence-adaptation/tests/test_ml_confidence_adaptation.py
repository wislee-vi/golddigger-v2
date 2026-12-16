"""Synthetic fixtures only."""
import unittest
from dataclasses import FrozenInstanceError, replace
from math import log
from random import Random

from ml_confidence_adaptation import Fold, Row, adapt, guardian, metrics, temperature
from ml_confidence_adaptation.models import DAY, _search


def fixture():
    rng = Random(71)
    def block(start):
        rows = []
        for i in range(32):
            t = (start+i)*DAY
            x = tuple(rng.uniform(-.0002, .0002) for _ in range(5))
            y = int(x[0]+x[1] > 0) ^ int(i % 7 == 0)
            rows.append(Row(t, x, t+3600, y))
        return tuple(rows)
    return Fold(block(1), block(36), block(71), 104*DAY)


class ConfidenceAdaptation(unittest.TestCase):
    def setUp(self):
        self.f = fixture()

    def test_vectors(self):
        for p in ((), (.5,), (.1, .2, .7), (.2, .7), (-1, 2), (True, 0),
                  (float('nan'), .5), (float('inf'), 0), ('0', 1)):
            with self.assertRaises(ValueError):
                temperature(p, 1)
        self.assertAlmostEqual(temperature((.2, .8), .5)[1], 16/17)
        self.assertLess(metrics(((0, 1),), (0,))['log_loss'], 28)

    def test_metrics(self):
        m = metrics(((.75, .25), (.25, .75)), (0, 1))
        self.assertEqual(m['brier'], .0625)
        self.assertAlmostEqual(m['log_loss'], -log(.75))
        self.assertEqual(m['reliability'][1], (1, .25, 0))
        self.assertEqual(m['reliability'][2], (0, None, None))
        with self.assertRaises(ValueError):
            metrics((), ())

    def test_chronology(self):
        f = self.f
        for left, right in (('train', 'calibration'), ('calibration', 'test')):
            rows = getattr(f, left)
            for delay in (-DAY, 1):
                bad = replace(rows[0], matured=getattr(f, right)[0].as_of+delay)
                with self.assertRaises(ValueError):
                    replace(f, **{left: (bad,)+rows[1:]})
        for kwargs in (dict(as_of=f.test[-1].as_of), dict(train=f.train[::-1]),
                       dict(train=f.train*5), dict(test=f.test[:1]*2)):
            with self.assertRaises(ValueError):
                replace(f, **kwargs)
        for kwargs in (dict(x=(float('nan'),)*5), dict(y=2), dict(as_of=None),
                       dict(matured=f.train[0].as_of)):
            with self.assertRaises(ValueError):
                replace(f.train[0], **kwargs)

    def test_holdout_isolation(self):
        f = self.f
        changed = replace(f, test=tuple(replace(r, y=1-r.y, x=(0.,)*5) for r in f.test))
        a, b = guardian(f), guardian(changed)
        self.assertEqual(set(a), {'fidelity', 'rbf'})
        for key in a:
            model, report = a[key]
            self.assertEqual(model, b[key][0])
            self.assertNotEqual(report, b[key][1])
            self.assertEqual(sum(v[0] for v in report['reliability']), 32)
            with self.assertRaises(ValueError):
                model.predict(f.test[0].x, as_of=model.ready_after)
        self.assertEqual(adapt(f), adapt(changed))

    def test_calibration_only(self):
        f = self.f
        changed = replace(f, calibration=tuple(replace(r, y=1-r.y) for r in f.calibration))
        a, b = guardian(f), guardian(changed)
        for k in a:
            self.assertEqual(a[k][0].kernel, b[k][0].kernel)
            self.assertNotEqual(a[k][0].scale, b[k][0].scale)

    def test_abstain(self):
        f = self.f
        for key in ('train', 'calibration'):
            rows = getattr(f, key)
            for small in ((), rows[:19], tuple(replace(r, y=1) for r in rows)):
                g = replace(f, **{key: small})
                self.assertIsNone(guardian(g))
                self.assertIsNone(adapt(g))
        train = tuple(replace(r, y=i%2, x=(0.,)*5) for i, r in enumerate(f.train))
        model, report = guardian(replace(f, train=train, test=()))['fidelity']
        self.assertIsNone(report)
        self.assertIsNone(model.decide((0.,)*5, as_of=f.test[0].as_of))

    def test_budget(self):
        for budget in (8, 23, 64):
            paths = []
            for method in (True, False):
                calls = []
                def objective(mask):
                    calls.append(mask)
                    return abs(mask-13)
                result = _search(objective, 7, budget, method)
                self.assertEqual(len(calls), budget)
                self.assertEqual(result.evaluations, budget)
                self.assertEqual(result.mask, min(calls, key=lambda m: (abs(m-13), m)))
                self.assertEqual(result.tuning_brier, min(abs(m-13) for m in calls))
                paths.append(calls[:budget])
            self.assertEqual(paths[0][:4], paths[1][:4])
            self.assertNotEqual(paths[0], paths[1])
        for kwargs in (dict(seed=-1), dict(seed=True), dict(budget=7), dict(budget=65)):
            with self.assertRaises(ValueError):
                adapt(self.f, **kwargs)

    def test_drift_review_only(self):
        f = self.f
        def labels(rows, n):
            return tuple(replace(r, y=int(i<n)) for i, r in enumerate(rows))
        stable = replace(f, train=labels(f.train, 16), calibration=labels(f.calibration, 16))
        self.assertFalse(adapt(stable, budget=8).drift)
        shifted = replace(stable, calibration=labels(f.calibration, 24))
        p = adapt(shifted, budget=8)
        self.assertEqual(p, adapt(shifted, budget=8))
        self.assertTrue(p.drift)
        self.assertEqual(p.prevalence_shift, .25)
        self.assertEqual(p.status, 'manual_review_required')
        with self.assertRaises(FrozenInstanceError):
            p.status = 'approved'
        self.assertFalse(hasattr(p, 'apply'))
