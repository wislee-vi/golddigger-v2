import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reconciliation.audit import IST, audit, diagnose, index, reconcile_held

DAY = "2026-11-02"
START = int(datetime(2026, 11, 2, 9, 15, tzinfo=IST).timestamp())
KEY = ("2026-12-29", 23000, "CALL", 65)


def bar(m, strike=23000):
    return [DAY, START + m*60, KEY[0], strike, "CALL", 65, 10, 12, 9, 11]


class Coverage(unittest.TestCase):
    def test_return_does_not_repair(self):
        grid = index([bar(2), bar(0)])[DAY]
        result = reconcile_held(grid, KEY, 0, 2)
        self.assertEqual(result, dict(status="UNRESOLVED", first_missing=1,
                                      blocks_entry=True, exit_price=None))
        counts = diagnose({DAY: grid})["totals"]
        self.assertEqual((counts["returned_minutes"], counts["absent_to_cutoff_minutes"]),
                         (1, 372))

    def test_wrong_contract(self):
        for i, value in enumerate(("2027-01-25", 23050, "PUT", 75)):
            other = bar(1)
            other[2+i] = value
            grid = index([bar(0), other])[DAY]
            self.assertEqual(reconcile_held(grid, KEY, 0, 1)["first_missing"], 1)

    def test_cutoff_never_exits(self):
        grid = index([bar(374)])[DAY]
        result = reconcile_held(grid, KEY, 374, 374)
        self.assertEqual(result["status"], "COVERED_TO_CUTOFF")
        self.assertTrue(result["blocks_entry"])
        self.assertIsNone(result["exit_price"])
        self.assertEqual(diagnose({DAY: grid})["future_minutes"][1], {"censored": 1})
        with self.assertRaises(ValueError):
            reconcile_held(grid, KEY, 374, 375)

    def test_classification(self):
        for reason, offsets in (("outside_full_band", range(1, 8)),
                                ("outside_irregular_band", [1, 2]),
                                ("interior_hole", [-1, 1]), ("empty_minute", [])):
            rows = [bar(373)] + [bar(374, 23000+50*i) for i in offsets]
            report = diagnose(index(rows))
            self.assertEqual(report["totals"][reason], 1)
            self.assertEqual(report, diagnose(index(reversed(rows))))

    def test_grid_and_horizons(self):
        grid = index([bar(m) for m in range(3, 375) if m % 11])[DAY]
        report = diagnose({DAY: grid})
        self.assertEqual(report["sessions"][DAY]["empty_starts_ist"][:3],
                         ["09:15", "09:16", "09:17"])
        for n, counts in report["future_minutes"].items():
            self.assertEqual(sum(counts.values()), len(grid))
            self.assertEqual(counts["gap"], sum(
                reconcile_held(grid, KEY, m+1, m+n)["first_missing"] is not None
                for m in grid if m+n <= 374))

    def test_bad_input(self):
        for i, value in ((1, START+1), (1, START-60), (2, "2026-10-01"),
                         (3, 0), (4, "CE"), (5, True), (6, float("nan")), (7, 8)):
            row = bar(0)
            row[i] = value
            with self.assertRaises(ValueError):
                index([row])
        with self.assertRaises(ValueError):
            index([bar(0), bar(0)])

    def test_digest_before_parse(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path/"manifest.json").write_text(json.dumps({"snapshot_sha256": "bad"}))
            (path/"candles.json").write_text("bad")
            with self.assertRaisesRegex(ValueError, "digest"):
                audit(path)
