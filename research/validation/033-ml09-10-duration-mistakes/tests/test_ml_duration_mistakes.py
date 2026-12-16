import unittest
from dataclasses import replace
from math import cos

from ml_duration_mistakes import Observation, partition, fit_duration, fit_mistakes
from ml_duration_mistakes.models import _state, _fidelity

DAY = 1440


def row(i):
    t = i * DAY + 60
    return Observation(t, t-1, (i % 2,) * 5, 2 if i % 2 else 6,
                       i % 4 != 0, t+10, "risk" if i % 2 else "entry", (-1)**i)


ROWS = tuple(map(row, range(24)))
SPLIT = dict(calibration=12*DAY, test=16*DAY, as_of=24*DAY, embargo=30)


def predict(model, r):
    return model.predict(r.x, available=r.available, as_of=r.as_of)


class Models(unittest.TestCase):
    def test_state(self):
        self.assertAlmostEqual(_fidelity(_state((0.,)*5), _state((.4,)*5)), cos(.4)**10)

    def test_purge(self):
        rows = list(ROWS)
        for i in (11, 15, 23):
            rows[i] = replace(rows[i], matured=(i+1)*DAY-30)
        self.assertEqual(tuple(map(len, partition(rows, **SPLIT))), (11, 3, 7))
        rows[10] = replace(rows[10], matured=17*DAY)
        self.assertEqual(len(partition(rows, **SPLIT)[0]), 10)
        self.assertIsNone(partition(rows[:16], **SPLIT))

    def test_future_isolation(self):
        changed = ROWS[:12] + tuple(replace(r, x=(999,)*5, verdict="none",
                                           duration=1, event=True) for r in ROWS[12:])
        for fit in (fit_duration, fit_mistakes):
            pair = fit(partition(ROWS, **SPLIT)[0], cutoff=12*DAY)
            self.assertEqual(pair, fit(partition(changed, **SPLIT)[0], cutoff=12*DAY))
            self.assertEqual(pair[0].scale, ((0, 1),)*5)
            with self.assertRaises(ValueError):
                fit(ROWS[:3]+(replace(ROWS[3], matured=12*DAY),), cutoff=12*DAY)
            for model in pair:
                with self.assertRaises(ValueError):
                    predict(model, ROWS[4])
                with self.assertRaises(ValueError):
                    model.predict((0,)*5, available=14*DAY, as_of=13*DAY)

    def test_tied_censor(self):
        rows = tuple(replace(row(i), x=(0,)*5, duration=2+i//2, event=i%2 == 0)
                     for i in range(4))
        for model in fit_duration(rows, cutoff=4*DAY):
            self.assertEqual(predict(model, row(5)), ((0, 1.), (2, .75), (3, .375)))
        for model in fit_duration(tuple(replace(r, event=False) for r in rows), cutoff=4*DAY):
            self.assertEqual(predict(model, row(5))[-1], (3, 1.))

    def test_empty_repair_and_ties(self):
        # Seed selects 2 and 0, identical points.
        rows = tuple(replace(r, verdict="unknown") for r in ROWS[:4])
        for model in fit_mistakes(rows, cutoff=4*DAY):
            self.assertGreater(model.iterations, 1)
            self.assertEqual(predict(model, row(4)), (0, "unknown"))
            self.assertEqual(predict(model, row(5)), (1, "unknown"))
        tied = tuple(replace(r, verdict="risk" if i < 2 else "none") for i, r in enumerate(rows))
        for model in fit_mistakes(tied, cutoff=4*DAY):
            self.assertEqual(predict(model, row(4))[1], "unknown")
        self.assertIsNone(fit_mistakes(rows, cutoff=4*DAY, k=3))

    def test_loss_separation(self):
        rows = ROWS[:12]
        pair = fit_mistakes(rows, cutoff=12*DAY)
        self.assertEqual(pair, fit_mistakes(tuple(replace(r, net_r=-r.net_r) for r in rows),
                                            cutoff=12*DAY))
        other = fit_mistakes(tuple(replace(r, verdict="unknown") for r in rows), cutoff=12*DAY)
        for a, b in zip(pair, other):
            self.assertEqual(a.medoids, b.medoids)

    def test_validation(self):
        for kw in (dict(x=(float("nan"),)*5), dict(x=()), dict(duration=0),
                   dict(matured=61), dict(event=1), dict(available=61), dict(verdict="loss")):
            with self.assertRaises(ValueError):
                replace(row(0), **kw)
        for fit in (fit_duration, fit_mistakes):
            self.assertIsNone(fit(ROWS[:3], cutoff=4*DAY))
            for bad in (ROWS[::-1], ROWS*6, (row(0),)*4):
                with self.assertRaises(ValueError):
                    fit(bad, cutoff=25*DAY)

    def test_metrics(self):
        train, cal, test = partition(ROWS, **SPLIT)
        self.assertEqual((len(train), len(cal), len(test)), (12, 4, 8))
        for d, m in zip(fit_duration(train, cutoff=12*DAY), fit_mistakes(train, cutoff=12*DAY)):
            errors = []
            hits = 0
            for r in test:
                curve = predict(d, r)
                self.assertTrue(all(0 <= b <= a <= 1 for (_, a), (_, b) in zip(curve, curve[1:])))
                s = dict(curve)[2]
                errors.append((s - (r.duration > 2))**2)
                hits += predict(m, r)[1] == r.verdict
            brier = sum(errors)/len(errors)
            self.assertAlmostEqual(brier, (1/33)**2 if d.quantum_inspired else .25)
            self.assertEqual(hits, 8)
            print(f"fidelity={d.quantum_inspired} Brier@2={brier:.8f} reviews={hits}/8")
