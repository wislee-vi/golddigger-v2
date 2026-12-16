"""Deterministic synthetic development fixtures only."""
from dataclasses import replace
from itertools import product
from math import cos, sin, log
import unittest

from ml_entry_strike import (Candidate, Outcome, fit_entry, Contract, encode,
                             solve, enumerate_exact)
from ml_entry_strike.models import DAY, fidelity

CUT = 24*DAY


def fixture():
    rows, labels = [], []
    for i in range(32):
        t = i*DAY+100
        key = f'e{i}'
        rows.append(Candidate(key, t, t-1, True, (i%2, i%3, i%5, 1, i%4)))
        labels.append(Outcome(key, t+60, True, 1+2*(i%2), 1))
    return rows, labels


def fit(rows, labels):
    return fit_entry(rows, labels, calibration_start=16*DAY, as_of=CUT)


def metrics():
    rows, labels = fixture()
    model = fit(rows[:24], labels[:24])
    predictions = [model.predict(c, as_of=c.decision) for c in rows[24:]]
    y = [int(o.gross > o.fees) for o in labels[24:]]
    return [(sum((p-t)**2 for p, t in zip(ps, y))/len(y),
             -sum(log(p if t else 1-p) for p, t in zip(ps, y))/len(y),
             sum((p >= .5) == t for p, t in zip(ps, y))) for ps in zip(*predictions)]


class EntryTests(unittest.TestCase):
    def test_overlap(self):
        def state(xs):
            a = [1.]
            for x in xs:
                a = [v*f(x) for v in a for f in (cos, sin)]
            return a
        a, b = (.2, .3, -.7, .1, 0), (.4, 0, -.6, .9, .1)
        self.assertAlmostEqual(fidelity(a, b), sum(x*y for x,y in zip(state(a), state(b)))**2)

    def test_fit_and_fees(self):
        rows, labels = fixture()
        model = fit(rows, labels)
        self.assertEqual((len(model.train_ids), len(model.calibration_ids)), (15, 7))
        self.assertEqual(model.scale[3], 1)
        self.assertIsNone(fit(rows, [replace(o, fees=0) for o in labels]))
        for brier, loss, hits in metrics():
            self.assertTrue(0 < brier < .25 and 0 < loss < .7 and hits >= 6)

    def test_future_independence(self):
        rows, labels = fixture()
        frozen = fit(rows[:24], labels[:24])
        rows[24] = replace(rows[24], features=(999,)*5)
        labels[25] = replace(labels[25], gross=-500)
        self.assertEqual(frozen, fit(rows[::-1], labels[::-1]))
        rows[16] = replace(rows[16], features=(77,)*5)
        changed = fit(rows, labels)
        self.assertEqual(frozen.center, changed.center)
        self.assertEqual(frozen.kernel.weights, changed.kernel.weights)
        self.assertEqual(frozen.logistic.weights, changed.logistic.weights)
        self.assertNotEqual(frozen.kernel.offset, changed.kernel.offset)

    def test_purge_and_exclusions(self):
        rows, labels = fixture()
        rows[0] = replace(rows[0], eligible=False, features=(999,)*5)
        labels[1] = replace(labels[1], resolved=False)
        labels[2] = replace(labels[2], matured=16*DAY+1)
        labels[3] = replace(labels[3], matured=15*DAY)
        labels[16] = replace(labels[16], matured=CUT+1)
        del labels[4]
        model = fit(rows, labels)
        self.assertEqual(model.train_ids, tuple(f'e{i}' for i in range(5,15)))
        self.assertEqual(model.calibration_ids, tuple(f'e{i}' for i in range(17,23)))
        self.assertEqual(model.center[0], .5)
        self.assertIsNone(fit(rows, labels[:14]))
        self.assertIsNone(fit(rows, labels[10:]))
        self.assertIsNone(model.predict(replace(rows[24], eligible=False), as_of=rows[24].decision))

    def test_session_minimum(self):
        rows, labels = fixture()
        for i in range(15):
            rows[i] = replace(rows[i], decision=100+i, available=99)
        self.assertIsNone(fit(rows, labels))

    def test_validation(self):
        rows, labels = fixture()
        for changes in (dict(available=101), dict(features=(0,)*4),
                        dict(features=(float('nan'),)*5), dict(eligible=1)):
            with self.assertRaises(ValueError):
                fit([replace(rows[0], **changes)]+rows[1:], labels)
        for changes in (dict(matured=100), dict(fees=-1), dict(resolved=None)):
            with self.assertRaises(ValueError):
                fit(rows, [replace(labels[0], **changes)]+labels[1:])
        for xs, ys in ((rows*5, labels), (rows, labels*5), (rows+rows[:1], labels),
                       (rows, labels+labels[:1])):
            with self.assertRaises(ValueError):
                fit(xs, ys)
        model = fit(rows, labels)
        for c, t in ((rows[22], rows[22].decision), (rows[24], CUT)):
            with self.assertRaises(ValueError):
                model.predict(c, as_of=t)


def contract(i, score, eligible=True):
    return Contract('Synthetic', 200, i+1, 'CE', 5, 99, eligible, score+6, 1, 2, 3)


class StrikeTests(unittest.TestCase):
    def test_parity(self):
        for scores in product(range(-2, 3), repeat=3):
            for flags in product((False, True), repeat=3):
                cs = [contract(i,s,flags[i]) for i,s in enumerate(scores)]
                self.assertEqual(solve(cs, as_of=100), enumerate_exact(cs, as_of=100))

    def test_objective(self):
        q = encode([contract(0,999,False), contract(1,-3), contract(2,4)], as_of=100)
        self.assertEqual(q.allowed, 13)
        for mask in range(16):
            if mask in (1,4,8):
                self.assertEqual(q.energy(mask), -q.scores[mask.bit_length()-1])
            else:
                self.assertGreater(q.energy(mask), 0)

    def test_ties_flat_and_bound(self):
        for scores, result in (([], (0,0)), ([-1,-2], (0,0)), ([0], (0,0)),
                               ([3,3], (1,3)), (range(12), (12,11))):
            self.assertEqual(solve([contract(i,s) for i,s in enumerate(scores)], as_of=100), result)
        self.assertEqual(solve([contract(0,5,False)], as_of=100), (0,0))

    def test_invalid(self):
        c = contract(0,1)
        for changes in (dict(symbol=''), dict(expiry=100), dict(strike=0), dict(right='X'),
                        dict(lot=False), dict(available=101), dict(eligible=1), dict(risk=-1),
                        dict(spread=.1), dict(fees=None), dict(gross=-1000000)):
            with self.assertRaises(ValueError):
                solve([replace(c, **changes)], as_of=100)
        for cs in ([c,c], [contract(i,0) for i in range(13)]):
            with self.assertRaises(ValueError):
                solve(cs, as_of=100)
