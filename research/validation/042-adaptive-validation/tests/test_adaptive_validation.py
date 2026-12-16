from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta
import sqlite3
import unittest
from unittest.mock import patch

from adaptive_validation import models as v


class Adaptive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = v.synthetic(True)
        cls.model = v.shadow.freeze(dict(ML11=cls.data, ML12=cls.data))

    def test_drift_and_rollback(self):
        d = self.data
        before = v.replay(self.model, d.cutoff)
        self.assertEqual(before["ML11"].reason, "low_confidence")
        result = before["ML12"]
        self.assertTrue(result.shadow_only)
        p = result.challenger
        self.assertTrue(p.drift)
        self.assertEqual(p.prevalence_shift, .25)
        self.assertEqual(p.status, "manual_review_required")
        self.assertEqual(result.baseline, p.random_search)
        self.assertGreater(p.annealing.tuning_brier, p.random_search.tuning_brier)
        with self.assertRaises(FrozenInstanceError):
            p.status = "approved"
        with self.assertRaises(FrozenInstanceError):
            p.annealing.mask = 31
        stable = v.synthetic()
        other = v.shadow.freeze(dict(ML12=stable))
        alternative = v.replay(other, d.cutoff)["ML12"]
        self.assertFalse(alternative.challenger.drift)
        self.assertNotEqual(alternative.fit_sha256, result.fit_sha256)
        with patch.object(v.native, "adapt", side_effect=AssertionError), \
             patch.object(v.native, "guardian", side_effect=AssertionError):
            self.assertEqual(before, v.replay(self.model, d.cutoff))
        rebuilt = v.shadow.freeze(dict(ML11=d, ML12=d))
        self.assertEqual(before, v.replay(rebuilt, d.cutoff))

    def test_maturity_embargo_support_and_partition(self):
        d = self.data
        late = replace(d.rows[19], matured=d.calibration - v.native.DAY)
        cases = [(replace(d, cutoff=d.cutoff-1), "unsupported_development"),
                 (replace(d, rows=d.rows[:19]+(late,)+d.rows[20:]), "unsupported_development"),
                 (replace(d, rows=d.rows[:-1]), "insufficient_support"),
                 (replace(d, partition="observed"), "unsupported_development"),
                 (replace(d, partition="holdout"), "unsupported_development")]
        for data, reason in cases:
            model = v.shadow.freeze(dict(ML11=data, ML12=data))
            for key in ("ML11", "ML12"):
                r = v.replay(model, data.cutoff)[key]
                self.assertEqual(r.reason, reason)
                self.assertIsNone(r.challenger)

    def test_future_outcome_cannot_change_search(self):
        d = self.data
        t = d.cutoff + 2*v.native.DAY
        def search(y):
            future = v.native.Row(t, (0.,)*5, t+1, y)
            return v.native.adapt(v.native.Fold(d.rows[:20], d.rows[20:], (future,), t+1))
        self.assertEqual(search(0), search(1))
        self.assertEqual(search(0), v.replay(self.model, d.cutoff)["ML12"].challenger)

    def test_query_clocks(self):
        t = self.data.cutoff
        for at, known, reason in [(t-1,t-1,"before_cutoff"), (t,t+1,"invalid_timestamp"),
                                  (t,t-1,"invalid_timestamp")]:
            r = self.model.evaluate({"ML12": v.shadow.Query(at, known)})["ML12"]
            self.assertEqual(r.reason, reason)
            self.assertIsNone(r.challenger)

    def test_observed_evidence_only(self):
        with patch.object(v.shadow, "freeze", side_effect=AssertionError):
            calls, counts = v.observed_summary()
        self.assertEqual(calls, 20720)
        self.assertEqual(counts["ML12"], {"missing_input": calls})
        for value in (b"changed", FileNotFoundError()):
            with patch.object(v.Path, "read_bytes", side_effect=[value]):
                with self.assertRaisesRegex(RuntimeError, "BLOCKED"):
                    v.observed_summary()


class Feedback(unittest.TestCase):
    def setUp(self):
        self.store = v.memory.Store()
        self.addCleanup(self.store.db.close)
        self.t = datetime(2025, 1, 2, 10, tzinfo=v.memory.IST)
        self.minute = timedelta(minutes=1)
        self.source = v.memory.fingerprint("synthetic")

    def read(self, kind, offset=0):
        return list(self.store.read(kind, self.t + offset*self.minute))

    def test_delayed_feedback_and_expiry(self):
        data = v.synthetic()
        frozen = v.shadow.freeze(dict(ML11=data, ML12=data))
        original = v.replay(frozen, data.cutoff)
        stream = v.cache.Cache(self.store)
        for i in range(6):
            t = self.t + (i-5)*self.minute
            item = stream.push(v.cache.Bar("NIFTY", t, t, 100+i, v.memory.fingerprint(i)), t)
        key, _ = item
        def label(delay):
            return self.store.label(key, t, 5, t+delay*self.minute, -1, self.source)
        with self.assertRaises(ValueError):
            label(4)
        evidence = label(7)
        self.assertFalse(self.read("label", 6))
        self.assertEqual(self.read("label", 7)[0]["value"], -1)
        with self.assertRaises(sqlite3.IntegrityError):
            label(8)
        self.assertFalse(self.read("mistake", 7))
        self.store.remember("strategy", t+7*self.minute, t+9*self.minute,
                            evidence, "v1", "failed_trial", 1, "REJECTED")
        self.assertFalse(self.read("strategy", 6))
        self.assertEqual(self.read("strategy", 7)[0]["status"], "REJECTED")
        self.assertFalse(self.read("strategy", 9))
        self.assertEqual(self.read("strategy", 7)[0]["source"], evidence)
        self.assertFalse(self.read("proposal", 9))
        self.assertEqual(original, v.replay(frozen, data.cutoff))

    def test_review_budget_and_failed_write_rollback(self):
        base = dict(neighbors=32, radius=.02, scale=1., kernel="euclidean")
        def submit(n, split="development"):
            return v.queue.propose(self.store, self.t, base, "neighbors", n,
                                   self.source, split=split)
        for n, split in [(9,"development"), (20,"holdout")]:
            with self.assertRaises(ValueError):
                submit(n, split)
        for n in (20, 21, 22):
            submit(n)
        saved = self.read("proposal")
        self.assertEqual(len(saved), 3)
        with self.assertRaises(ValueError):
            submit(23)
        for sql in ("UPDATE records SET body='{}'", "DELETE FROM records"):
            with self.assertRaises(sqlite3.IntegrityError), self.store.db:
                self.store.db.execute(sql)
        self.assertEqual(saved, self.read("proposal"))
        self.assertEqual(base["neighbors"], 32)
        for row in saved:
            self.assertEqual(row["status"], "review_pending")
            self.assertEqual(row["baseline"], base)
            self.assertEqual(row["evidence"], self.source)
