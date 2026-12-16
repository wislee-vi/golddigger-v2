"""Deterministic synthetic sessions, never market evidence."""
import math
import unittest

from ml_bear_handover import Window, Label, Confirmation, fit_pair
from ml_bear_handover.models import _state, _kernel

DAY = 1440
CAL, TEST = 32*DAY, 48*DAY
TASKS = ("ML03", "ML04")


def fixture(task, i):
    t = i*DAY + 600
    positive = i % 2
    direction = 1 if positive else -1
    pattern = ([-direction]*5 if task == "ML03" else
               [-direction]*2 + [direction]*3)
    shift = .8 if i >= 48 else 0
    values = [(x + shift + ((i*7+j*3) % 11-5)*.09)*.001
              for j, x in enumerate(pattern)]
    w = Window(t, tuple((t-4+j, x) for j, x in enumerate(values)))
    return w, Label(t, t+(20 if task == "ML03" else 10),
                    positive ^ int(i % 13 == 0))


def data(task):
    return [list(col) for col in zip(*(fixture(task, i) for i in range(48)))]


def fit(task, w, y, **kw):
    return fit_pair(task, w, y, calibration_start=CAL, test_start=TEST, **kw)


class Research(unittest.TestCase):
    def test_fidelity(self):
        a, b = (.3,)*5, (-.2,)*5
        self.assertEqual(len(_state(a)), 32)
        self.assertAlmostEqual(_kernel("fidelity", _state(a), _state(b)),
                               math.cos(.5)**10)

    def test_shifted_test_sessions(self):
        for task in TASKS:
            pair = fit(task, *data(task))
            self.assertEqual(pair, fit(task, *data(task)))
            for model in pair:
                self.assertEqual(model.counts, (32, 16))
                self.assertTrue(0 < max(map(abs, model.weights)) <= 1)
                results = []
                for i in range(48, 72):
                    w, y = fixture(task, i)
                    c = model.predict(w)
                    self.assertEqual(c.as_of, w.as_of)
                    self.assertTrue(0 < c.probability < 1)
                    results.append((c.probability, y.value, c.confirmed))
                brier = sum((p-y)**2 for p,y,_ in results)/24
                loss = -sum(math.log(p if y else 1-p) for p,y,_ in results)/24
                n = sum(c for _,_,c in results)
                hits = sum(y*c for _,y,c in results)
                print(f"{task} {model.kind}: Brier={brier:.6f} logloss={loss:.6f} "
                      f"confirmed={n}/24 hits={hits}")
                self.assertEqual(n, 0 if task == "ML03" else 10)

    def test_familiar_pattern_replay(self):
        for task in TASKS:
            w, _ = fixture(task, 1)
            replay = Window(TEST+w.as_of, tuple((TEST+t,x) for t,x in w.history))
            for model in fit(task, *data(task)):
                self.assertTrue(model.predict(replay).confirmed)

    def test_calibration_separation(self):
        for task in TASKS:
            w, y = data(task)
            original = fit(task, w, y)
            y[32:] = [Label(l.as_of, l.matured, 1-l.value) for l in y[32:]]
            for a, b in zip(original, fit(task, w, y)):
                self.assertEqual((a.scale,a.vectors,a.weights), (b.scale,b.vectors,b.weights))
                self.assertNotEqual(a.calibration, b.calibration)
            w[-1] = Window(w[-1].as_of, tuple((t,.99) for t,_ in w[-1].history))
            self.assertEqual(original[0].scale, fit(task,w,y)[0].scale)

    def test_maturity_purge_embargo(self):
        for task in TASKS:
            w, y = data(task)
            for i, cutoff in [(30,CAL),(31,CAL),(46,TEST),(47,TEST)]:
                y[i] = Label(w[i].as_of, cutoff + (1 if i%2 else -30), 1)
            expected = fit(task,w,y[:30]+y[32:46])
            self.assertEqual(fit(task,w,y), expected)
            self.assertEqual(expected[0].counts, (30,14))
            for model in expected:
                self.assertEqual(model.predict(w[-1]), Confirmation(w[-1].as_of))

    def test_insufficient_and_missing(self):
        for task in TASKS:
            w,y = data(task)
            q,_ = fixture(task,48)
            for labels in ([], y[:39], y[13:], [Label(l.as_of,l.matured,1) for l in y]):
                for m in fit(task,w,labels):
                    self.assertEqual(m.predict(q), Confirmation(q.as_of))
            for m in fit(task,w,y):
                for h in ((), q.history[:-1], q.history[:2]+q.history[3:]):
                    self.assertEqual(m.predict(Window(q.as_of,h)), Confirmation(q.as_of))
                with self.assertRaises(ValueError):
                    m.predict(y[0])

    def test_causal_change(self):
        for m in fit("ML04", *data("ML04")):
            q,_ = fixture("ML04", 49)
            t = q.as_of
            flat = Window(t, tuple((s,-.001) for s,_ in q.history))
            self.assertFalse(m.predict(flat).confirmed)
            self.assertTrue(m.predict(q).confirmed)
            self.assertEqual(m.predict(q), m.predict(q))
            self.assertEqual(m._vector(flat)[-1], 0)

    def test_invalid(self):
        for h in (((11,0),), ((8,0),(8,0)), ((10,float("nan")),), ((10,2),)):
            with self.assertRaises(ValueError):
                Window(10,h)
        for args in [(1,1,1),(1,2,True),(1,3,2)]:
            with self.assertRaises(ValueError):
                Label(*args)
        w,y = data("ML03")
        for a,b in [(w[::-1],y),(w*3,[]),(w,y+y),(w+[fixture("ML03",48)[0]],y),
                    (w[:-1],y), (w+[w[-1]],y)]:
            with self.assertRaises(ValueError):
                fit("ML03",a,b)
        with self.assertRaises(ValueError):
            fit("ML03",w,y,embargo=0)
