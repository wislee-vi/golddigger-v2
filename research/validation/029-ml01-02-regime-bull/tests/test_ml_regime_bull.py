import math
import unittest
from dataclasses import replace

from ml_regime_bull import Snapshot, Outcome, features, fidelity, rbf, fit_pair, partition
from ml_regime_bull.models import _svc

CUTS = dict(calibration=400, test=600, as_of=810, embargo=2)


def fixture(task):
    snapshots, outcomes = [], []
    for i in range(80):
        t = 10*i+10
        c = i % 4
        slope = (-1, 0, 1, 0)[c]*(1+.05*(i % 7))
        prices = tuple((t-5+j, 100+slope*j+.1*((j+i) % 2)) for j in range(6))
        snapshots.append(Snapshot(i, t, prices))
        label = ("down", "range", "up", "range")[c] if task == "ML01" else (
            "yes" if c == 2 else "no")
        outcomes.append(Outcome(t, t+3, label))
    return snapshots, outcomes


def state(x):
    amplitudes = [1.]
    for angle in x:
        amplitudes = [v*r for v in amplitudes for r in (math.cos(angle), math.sin(angle))]
    return amplitudes


def metrics(task):
    a, b, test = fit_pair(task, *fixture(task), **CUTS)
    for m in (a, b):
        pairs = [(m.predict(s), y) for s, y in test]
        yield m.method, len(test), sum(p != 'unknown' for p, y in pairs), sum(
            p == y for p, y in pairs)


class ResearchTests(unittest.TestCase):
    def test_overlap(self):
        xs = [(0.,)*5, (.75,)*5, (-.75,)*5, (.1, -.2, .3, -.4, .5)]
        for x in xs:
            self.assertEqual(len(state(x)), 32)
            for z in xs:
                overlap = sum(a*b for a, b in zip(state(x), state(z)))
                self.assertAlmostEqual(fidelity(x, z), overlap**2, places=13)
                for kernel in (rbf, fidelity):
                    self.assertEqual(kernel(x, x), 1)
                    self.assertEqual(kernel(x, z), kernel(z, x))
                    self.assertTrue(0 <= kernel(x, z) <= 1)
        for kernel in (rbf, fidelity):
            for w in ((1,-1,2,-2), (1,1,1,1), (0,0,-1,1)):
                self.assertGreaterEqual(sum(a*b*kernel(x,z) for a,x in zip(w,xs)
                                            for b,z in zip(w,xs)), -1e-12)
            for bad in [(0,)*4, (math.nan,)*5, (math.inf,)*5, (.76,)*5]:
                with self.assertRaises(ValueError):
                    kernel(bad, xs[0])

    def test_features(self):
        s = Snapshot(1, 6, tuple((i, 20) for i in range(1, 7)))
        self.assertEqual(features(s), (0.,)*5)
        for point in [(7,20), (5,20), (6,0), (6,math.nan), (6,True)]:
            with self.assertRaises(ValueError):
                features(replace(s, history=s.history[:-1]+(point,)))

    def test_maturity_and_embargo(self):
        x, y = fixture("ML02")
        for i, end in [(36,398), (37,401), (56,598), (57,605), (79,811)]:
            y[i] = replace(y[i], matured=end)
        y[1] = replace(y[1], label="unknown")
        groups = partition("ML02", x, y, **CUTS)
        self.assertEqual([len(g) for g in groups], [36,18,20])
        self.assertEqual([g[0][0].as_of for g in groups], [10,400,600])
        self.assertTrue(all(y[s.session].matured+2 < bound
                            for g,bound in zip(groups,(400,600)) for s,_ in g))

    def test_invalid_tables(self):
        x, y = fixture("ML01")
        for a, b in [(x*2,y*2), (x,y[:-1]), (x[::-1],y[::-1]),
                     ([replace(x[0], session=1)]+x[1:],y),
                     (x,[replace(y[0], matured=10)]+y[1:]),
                     (x,[replace(y[0], label="bull")]+y[1:])]:
            with self.assertRaises(ValueError):
                partition("ML01", a, b, **CUTS)
        for change in (dict(embargo=0), dict(test=400), dict(as_of=799)):
            with self.assertRaises(ValueError):
                partition("ML01", x, y, **(CUTS | change))

    def test_future_isolation(self):
        for task in ("ML01", "ML02"):
            x, y = fixture(task)
            before = fit_pair(task, x, y, **CUTS)[:2]
            x[-1] = replace(x[-1], history=x[-1].history[:-1]+((800, 9999),))
            y[-1] = replace(y[-1], label="unknown")
            self.assertEqual(before, fit_pair(task, x, y, **CUTS)[:2])
            x[40] = replace(x[40], history=x[40].history[:-1]+((410, 8888),))
            for old, new in zip(before, fit_pair(task, x, y, **CUTS)):
                self.assertEqual((old.scale, old.params), (new.scale, new.params))
                self.assertEqual(old.predict(x[40]), "unknown")
                with self.assertRaises(ValueError):
                    old.predict(y[40])

    def test_low_support(self):
        for task in ("ML01", "ML02"):
            x, y = fixture(task)
            for start, stop in ((2,39), (41,59)):
                labels = y.copy()
                for i in range(start, stop):
                    labels[i] = replace(y[i], label="unknown")
                for m in fit_pair(task, x, labels, **CUTS)[:2]:
                    self.assertEqual(m.predict(x[-1]), "unknown")

    def test_dual(self):
        a, b, _ = fit_pair("ML02", *fixture("ML02"), **CUTS)
        for m, kernel in zip((a,b), (fidelity,rbf)):
            beta, bias = m.params
            self.assertAlmostEqual(sum(beta), 0)
            objective = 0
            for x, y, v in zip(m.xs, m.ys, beta):
                sign = 2*y-1
                cap = len(beta)/(2*m.ys.count(y))
                self.assertTrue(-1e-9 <= sign*v <= cap+1e-9)
                f = sum(w*kernel(x,z) for w,z in zip(beta,m.xs))
                objective += sign*v-.5*v*f
                if 1e-7 < sign*v < cap-1e-7:
                    self.assertAlmostEqual(sign*(f+bias), 1, delta=.03)
            self.assertGreater(objective, 0)
            self.assertEqual(_svc([(0.,)*5]*2, [-1,1], [1,1], kernel),
                             ((-1.,1.), 0.))

    def test_matched_and_reproducible(self):
        for task in ("ML01", "ML02"):
            a,b,test = fit_pair(task, *fixture(task), **CUTS)
            self.assertEqual((a.scale,a.xs,a.ys), (b.scale,b.xs,b.ys))
            self.assertNotEqual(a.ys.count(0),a.ys.count(1))
            for method,total,covered,correct in metrics(task):
                print(task, method, "total/covered/correct", total, covered, correct)
                self.assertGreater(covered, 0)
                self.assertGreater(correct, 0)
            self.assertEqual((a,b,test), fit_pair(task, *fixture(task), **CUTS))

    def test_degenerate_and_reversed_labels(self):
        x, y = fixture("ML02")
        reverse = [replace(o, label="no" if o.label == "yes" else "yes") for o in y]
        for original, flipped in zip(fit_pair("ML02", x, y, **CUTS)[:2],
                                     fit_pair("ML02", x, reverse, **CUTS)[:2]):
            self.assertEqual(original.predict(replace(x[-1], session=1)), "unknown")
            self.assertEqual({original.predict(x[62]), flipped.predict(x[62])}, {"yes","no"})
        flat = [replace(s, history=tuple((t, 100) for t,_ in s.history)) for s in x]
        for task in ("ML01", "ML02"):
            for m in fit_pair(task, flat, fixture(task)[1], **CUTS)[:2]:
                self.assertEqual(m.predict(flat[-1]), "unknown")
