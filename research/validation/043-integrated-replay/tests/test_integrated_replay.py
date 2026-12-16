import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from integrated_replay import runner


class Replay(unittest.TestCase):
    def test_no_substitution(self):
        key = ('2026-12-29', 23200, 'CALL', 65)
        for i, change in enumerate(('2027-01-26', 23250, 'PUT', 50)):
            other = list(key)
            other[i] = change
            self.assertEqual(runner.continuity({key: 10}, {tuple(other): 10}), 1)
        self.assertEqual(runner.continuity({key: 10}, {}), 1)
        self.assertEqual(runner.continuity({key: 10}, {key: 12}), 0)

    def test_pin_failure(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'copy'
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                runner.pinned(path, runner.PATCH)

    def test_reproduce_including_native_cutoff_and_lockout_suite(self):
        report = runner.run()
        expected = Path(__file__).resolve().parents[1] / 'REPLAY-RESULTS.json'
        self.assertEqual(report, json.loads(expected.read_text()))
        self.assertFalse(report['integrated_acceptance'])
        self.assertEqual(report['risk_reconciliation'], 'DEFERRED')
        self.assertEqual(report['counters']['data_quality_waits'], 20720)
        self.assertEqual(sum(report['abstentions'].values()), 12 * 20720)
        self.assertEqual(report['overlapping_rejections']['listing'],
                         sum(report['screens'].values()))
        self.assertGreater(report['counters']['missing_same_key_next_minute'], 0)
        for key in ('qualified', 'risk_decisions', 'execution_calls', 'estimated_fills',
                    'observed_quotes', 'held_gaps', 'unresolved_positions', 'costs_applied_inr'):
            self.assertEqual(report[key], 0)
        self.assertIsNone(report['net_inr'])
