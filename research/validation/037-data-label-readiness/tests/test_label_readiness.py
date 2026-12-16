import unittest
from datetime import datetime

from label_readiness import models as m


class Leakage(unittest.TestCase):
    def setUp(self):
        self.start = int(datetime(2026, 9, 1, 9, 15, tzinfo=m.IST).timestamp())
        self.day = {self.start + i*60: 100 for i in range(375)}
        self.decision = self.start + 360
        self.end = self.decision + 300

    def labels(self, cutoff):
        return list(m.directions(self.day, 5, cutoff))

    def test_maturity_and_future_mutation(self):
        self.assertEqual(self.labels(self.end-1), [])
        before = self.labels(self.end)
        self.assertEqual(before[0].direction, 'range')
        self.day[self.end] = 999
        self.assertEqual(before, self.labels(self.end))
        self.day[self.end-60] = 101
        after = self.labels(self.end)[0]
        self.assertEqual(after.direction, 'up')
        self.assertEqual(after.band, before[0].band)
        self.assertIsNone(after.available_at)
        self.assertEqual(self.labels(self.decision), [])

    def test_gap_and_session_boundary(self):
        del self.day[self.decision]
        self.assertEqual(self.labels(self.end), [])
        self.day[self.start+86400] = 101
        with self.assertRaises(ValueError):
            self.labels(self.end)

    def test_seen_period(self):
        seen = int(datetime(2026, 11, 25, tzinfo=m.IST).timestamp())
        with self.assertRaises(ValueError):
            list(m.directions({seen+33300: 100}, 5, seen+86400))

    def test_embargo_and_reporting(self):
        self.assertFalse(m.eligible(100, 150, None, 200, 10))
        self.assertFalse(m.eligible(100, 150, 190, 200, 10))
        self.assertFalse(m.eligible(100, 150, 210, 200, 10))
        self.assertTrue(m.eligible(100, 150, 189, 200, 10))
        with self.assertRaises(ValueError):
            m.eligible(100, 150, 149, 200, 10)

    def test_gap_return_and_censor(self):
        counts = m.coverage([[371, 373, 374], [372]])
        self.assertEqual(counts['1'], dict(covered=1, gap=2, censored=1))
        self.assertEqual(counts['5']['censored'], 4)

    def test_original_revision_required(self):
        self.assertFalse(m.known_by(100, 90, None, 99, True))
        self.assertFalse(m.known_by(100, 90, 95, 101, True))
        self.assertFalse(m.known_by(100, 90, 95, 99, False))
        self.assertFalse(m.known_by(100, 90, 89, 99, True))
        self.assertTrue(m.known_by(100, 90, 95, 100, True))

    def test_duplicate_and_bad_ohlc(self):
        with self.assertRaises(ValueError):
            m.coverage([[1, 1]])
        with self.assertRaises(ValueError):
            m.validate_bar(100, 101, 99, float("nan"))

    def test_no_overnight_target(self):
        rows = self.labels(self.start+86400)
        self.assertEqual(len(rows), 73)
        self.assertTrue(all(r.end <= self.start+375*60 for r in rows))

    def test_pin_mismatch(self):
        with self.assertRaises(ValueError):
            m.verify(b'{}', '0'*64)


class Archives(unittest.TestCase):
    def test_real_audit(self):
        report = m.audit()
        self.assertEqual(report['development_sessions'], 56)
        self.assertEqual([sum(c.values()) for c in report['direction'].values()],
                         [4088, 1344, 672, 336, 168])
        self.assertEqual(report['options']['future']['15']['gap'], 15352)
        self.assertEqual(report['options']['missing_grid'], 117345)
        self.assertEqual(report['options']['probes']['unresolved'], 99)
        self.assertEqual(set(report['tasks']), {f'ML{i:02}' for i in range(1, 13)})
        for row in report['tasks'].values():
            self.assertFalse(row['qualified'])
            self.assertEqual(row['verified_labels'], 0)
            self.assertTrue(row['reasons'])
