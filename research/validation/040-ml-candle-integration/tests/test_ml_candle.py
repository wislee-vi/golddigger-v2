import json
from pathlib import Path
import unittest
from unittest.mock import patch

from ml_candle import adapter as a


class CandleTests(unittest.TestCase):
    start = 1788234300

    def bars(self, start):
        return [(start+i*60, 100+i) for i in range(6)]

    def test_native_clocks_and_features(self):
        t = self.start
        batch = a.queries(self.bars(t), t+360)
        self.assertEqual(set(batch), {"ML01", "ML02", "ML03", "ML04"})
        for key, q in batch.items():
            self.assertIs(type(q.payload), a.shadow.REGISTRY[key].payload)
            self.assertEqual(q.available, q.as_of)
            self.assertEqual(q.as_of, t//60+6)
            self.assertEqual(q.payload.history[-1][0], q.available)
        self.assertEqual(batch["ML01"].payload.history[0], (t//60+1, 100))
        self.assertEqual(batch["ML04"].payload.history[-1][1], 105/104-1)

    def test_reject_bad_windows(self):
        t = self.start
        rows = self.bars(t)
        for bad, decision in [(rows[:-1], t+360), (rows, t+300),
                              (rows[::-1], t+360), (rows, t+361),
                              (rows[:3]+rows[2:5], t+360),
                              (rows[:-1]+[(t+300, float("nan"))], t+360),
                              (self.bars(t+371*60), t+377*60),
                              (self.bars(t+85*86400), t+85*86400+360)]:
            with self.assertRaises(ValueError):
                a.queries(bad, decision)

    def test_digest_failure(self):
        with patch.object(a.audit, "ROOT", Path("/tmp/nonexistent-ml-candle-inputs")):
            with self.assertRaises(FileNotFoundError):
                a.sessions()
        with patch.dict(a.PINS, {"observed-index/nifty.json": "0"*64}):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                a.sessions()

    def test_observed_reproduction_without_fitting(self):
        with patch.object(a.shadow, "_fit", side_effect=AssertionError):
            report = a.observed()
        saved = Path(__file__).resolve().parents[1] / "ML-CANDLE-RESULTS.json"
        self.assertEqual(report, json.loads(saved.read_text()))
        self.assertEqual(report["calls"], 56*370)
        self.assertEqual(report["skipped_sessions_rows"], {"2026-11-08": 70})
        self.assertEqual(report["predictions"], 0)
        for key, counts in report["native_abstentions"].items():
            self.assertEqual(counts, {("missing_labels" if key <= "ML04"
                                       else "missing_input"): 20720})


class SyntheticOnly(unittest.TestCase):
    def test_ml01_fit_and_query(self):
        m = a.shadow.REGISTRY["ML01"].api
        rows, labels = [], []
        for i in range(60):
            slope = (-1, 0, 1, 0)[i%4]
            start = 1788234300 + i*86400
            bars = [(start+j*60, 100+slope*j) for j in range(6)]
            query = a.queries(bars, start+360)["ML01"]
            rows.append(query.payload)
            labels.append(m.Outcome(query.as_of, query.as_of+3,
                                    ("down", "range", "up")[slope+1]))
        dev = a.shadow.Development(query.as_of, tuple(rows[:-1]), tuple(labels[:-1]),
                                   rows[39].as_of)
        result = a.shadow.freeze({"ML01": dev}).evaluate({"ML01": query})["ML01"]
        self.assertIsNone(result.reason)
        self.assertIsNotNone(result.fit_sha256)
        self.assertIsNotNone(result.challenger)
        self.assertIsNotNone(result.baseline)
