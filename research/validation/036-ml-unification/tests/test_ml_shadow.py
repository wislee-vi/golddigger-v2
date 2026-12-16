import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from ml_shadow import REGISTRY, Development, Query, freeze
from ml_shadow.models import _load


def fixture():
    dev, queries = {}, {}
    for key, spec in REGISTRY.items():
        m = spec.api
        rows, labels = [], []
        if key in ("ML01", "ML02"):
            for i in range(60):
                t = (i+1)*10
                slope = (-1, 0, 1, 0)[i%4]
                x = m.Snapshot(i, t, tuple((t-5+j, 100+slope*j) for j in range(6)))
                rows.append(x)
                label = ("down", "range", "up")[slope+1] if key == "ML01" else (
                    "yes" if slope == 1 else "no")
                labels.append(m.Outcome(t, t+3, label))
            cal, cut = 400, 600
        elif key in ("ML03", "ML04"):
            for i in range(50):
                t = i*1440+600
                r = .001 if i%2 else -.001
                x = m.Window(t, tuple((t-4+j, -r if j < 2 or key == "ML03" else r)
                                      for j in range(5)))
                rows.append(x)
                labels.append(m.Label(t, t+20, i%2))
            cal, cut = 32*1440, 49*1440
        elif key == "ML05":
            for i in range(25):
                t = i*m.DAY+100
                x = m.Candidate(f'e{i}', t, t, True, (i%2,)*5)
                rows.append(x)
                labels.append(m.Outcome(x.key, t+60, True, 2*(i%2), 1))
            cal, cut = 16*m.DAY, 24*m.DAY
        elif key == "ML06":
            queries[key] = Query(100, 99, (m.Contract("SIM", 200, 50, "CE", 25,
                                                     99, True, 12, 1, 2, 3),))
            continue
        elif key in ("ML07", "ML08"):
            start = datetime(2025, 1, 1, tzinfo=timezone.utc)
            day = timedelta(days=1)
            contract = m.Contract("SIM", "INDEX", "A", start+90*day, 10000, "CE", 25)
            for i in range(43):
                t = start+i*day+timedelta(hours=10)
                p = 90+i*7%19
                x = m.Snapshot(contract, t, t, p, .2+i%5/100, 9990+i%21, p+i%6)
                end = t+m.HORIZON
                rows.append(x)
                labels.append(m.Label(contract, t, end, end, p+i%3-1))
            cal, cut = start+30*day, start+42*day
        elif key in ("ML09", "ML10"):
            cut = 12*1440
            for i in range(12):
                t = i*1440+60
                rows.append(m.Observation(t, t, (i%2,)*5, 2+i%2, i%4 != 0, t+10,
                                          "risk" if i%2 else "entry"))
            dev[key] = Development(cut, tuple(rows))
            queries[key] = Query(cut+60, cut, (1,)*5)
            continue
        else:
            for i in (*range(1, 25), *range(28, 52)):
                t = i*m.DAY
                rows.append(m.Row(t, ((2*(i%2)-1)*.0001,)*5, t+3600, i%2))
            cut = 54*m.DAY
            dev[key] = Development(cut, tuple(rows), calibration=28*m.DAY)
            queries[key] = Query(cut+1, cut, (.0001,)*5 if key == "ML11" else None)
            continue
        dev[key] = Development(cut, tuple(rows[:-1]), tuple(labels[:-1]), cal)
        queries[key] = Query(t, t, x)
    return dev, queries


class ShadowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev, cls.q = fixture()
        cls.shadow = freeze(cls.dev)

    def test_all_native_outputs(self):
        before = repr(self.shadow)
        with patch("builtins.open", side_effect=AssertionError), \
             patch("socket.socket", side_effect=AssertionError), \
             patch("subprocess.Popen", side_effect=AssertionError):
            out = self.shadow.evaluate(self.q)
            self.assertEqual(out, self.shadow.evaluate(self.q))
        self.assertEqual(before, repr(self.shadow))
        self.assertEqual(set(out), {f"ML{i:02}" for i in range(1, 13)})
        for k, r in out.items():
            with self.subTest(k=k):
                self.assertTrue(r.shadow_only)
                self.assertIsNone(r.reason)
                self.assertIsNotNone(r.challenger)
                self.assertIsNotNone(r.baseline)
                self.assertEqual(r.source_sha256, REGISTRY[k].sha256)
                if k != "ML06":
                    self.assertEqual(len(r.fit_sha256), 64)
        self.assertEqual(out["ML06"].challenger, (1, 6))
        self.assertEqual(out["ML10"].challenger[1], "risk")
        self.assertEqual(out["ML12"].challenger.status, "manual_review_required")
        self.assertAlmostEqual(sum(out["ML11"].challenger), 1)

    def test_future_and_clock_types(self):
        for k, q in self.q.items():
            with self.subTest(k=k):
                step = timedelta(seconds=1) if isinstance(q.as_of, datetime) else 1
                for bad in (replace(q, available=q.as_of+step), replace(q, as_of=True)):
                    self.assertEqual(self.shadow.evaluate({k: bad})[k].reason, "invalid_timestamp")
                if k in self.dev:
                    t = self.dev[k].cutoff-step
                    bad = replace(q, available=t, as_of=t)
                    self.assertEqual(self.shadow.evaluate({k: bad})[k].reason, "before_cutoff")

    def test_native_checks_and_isolation(self):
        for k in ("ML01", "ML03", "ML05", "ML06", "ML07", "ML08", "ML12"):
            q = self.q[k]
            step = timedelta(seconds=1) if isinstance(q.as_of, datetime) else 1
            out = self.shadow.evaluate(dict(self.q, **{k: replace(q, available=q.available-step)}))
            self.assertIsNotNone(out[k].reason)
            self.assertIsNone(out["ML09"].reason)

    def test_missing_unsupported_and_holdout(self):
        d = self.dev["ML01"]
        for change, expected in ((dict(labels=()), "missing_labels"),
                                 (dict(partition="seen_holdout"), "unsupported_development"),
                                 (dict(cutoff=500), "unsupported_development")):
            model = freeze({"ML01": replace(d, **change)})
            self.assertEqual(model.evaluate(self.q)["ML01"].reason, expected)
        self.assertEqual(self.shadow.evaluate({})["ML11"].reason, "missing_input")
        for k in self.q:
            bad = replace(self.q[k], payload=self.dev["ML01"].labels[0])
            self.assertEqual(self.shadow.evaluate({k: bad})[k].reason, "unsupported_input")

    def test_pins_and_frozen_records(self):
        with self.assertRaises(ImportError):
            _load(REGISTRY["ML01"].path, "0"*64)
        with self.assertRaises(TypeError):
            REGISTRY["ML01"] = None
        with self.assertRaises(FrozenInstanceError):
            self.shadow.evaluate(self.q)["ML01"].shadow_only = False

    def test_native_abstentions(self):
        q = self.q["ML05"]
        entry = replace(q, payload=replace(q.payload, eligible=False))
        q = self.q["ML06"]
        strike = replace(q, payload=(replace(q.payload[0], eligible=False),))
        q = self.q["ML04"]
        short = replace(q, payload=replace(q.payload, history=q.payload.history[1:]))
        out = self.shadow.evaluate(dict(ML04=short, ML05=entry, ML06=strike))
        for key, reason in (("ML04", "unconfirmed"), ("ML05", "ineligible"), ("ML06", "flat")):
            self.assertTrue(out[key].abstained)
            self.assertEqual(out[key].reason, reason)
        self.assertEqual(out["ML06"].challenger, (0, 0))

    def test_missing_reviews_and_immature_labels(self):
        d = self.dev["ML10"]
        unknown = replace(d, rows=tuple(replace(r, verdict="unknown") for r in d.rows))
        d = self.dev["ML05"]
        late = replace(d, labels=d.labels[:-1]+(replace(d.labels[-1], matured=d.cutoff+1),))
        out = freeze(dict(ML10=unknown, ML05=late)).evaluate(self.q)
        self.assertEqual(out["ML10"].reason, "missing_labels")
        self.assertEqual(out["ML05"].reason, "unsupported_development")
        self.assertEqual(out["ML12"].reason, "missing_labels")
