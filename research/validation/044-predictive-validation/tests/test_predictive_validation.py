import hashlib
import json
import unittest
from pathlib import Path

from predictive_validation import study as s


class Validation(unittest.TestCase):
    def test_purge_and_embargo(self):
        dates = [f'{i:03}' for i in range(56)]
        for fold in s.partitions(dates):
            parts = [fold[k] for k in ('train', 'tune', 'calibration', 'evaluation')]
            for a, b, gap in zip(parts, parts[1:], fold['embargo']):
                self.assertEqual(dates[dates.index(a[-1])+1:dates.index(b[0])], [gap])
        for bad in (dates[::-1], dates[:-1]+[s.CUTOFF], dates[:-1]+[dates[-2]]):
            with self.assertRaises(ValueError):
                s.partitions(bad)

    def test_real_windows(self):
        manifest = s.read('manifest', s.MANIFEST)
        days = s.sessions('nifty', manifest['nifty'])
        self.assertLess(max(days), s.CUTOFF)
        day = days[min(days)]
        for h in s.HORIZONS:
            rows = list(s.examples(day, h))
            self.assertEqual(len(rows), 369//h)
            x, _ = rows[0]
            self.assertEqual(x, next(s.examples({**day, 5+h: day[5]}, h))[0])
            self.assertEqual(list(s.examples(dict(list(day.items())[:5+h]), h)), [])
            self.assertLess(len(list(s.examples({k:v for k,v in day.items() if k != 6}, h))), len(rows))

    def test_calibration_and_rejection(self):
        m = s.metrics([((.2,.3,.5), 2)])
        self.assertEqual(m['abstention'], 1)
        self.assertIsNone(m['selective_accuracy'])
        self.assertIsNone(m['balanced_accuracy'])
        self.assertEqual(m['ece'], .5)
        self.assertAlmostEqual(m['brier'], .38)
        self.assertEqual(s.metrics([((.2,.2,.6), 2)])['abstention'], 0)

    def test_pin(self):
        with self.assertRaises(ValueError):
            s.read('manifest', 'bad')

    def test_report(self):
        report = json.loads((Path(s.__file__).parents[1]/'PREDICTIVE-RESULTS.json').read_text())
        self.assertEqual(report['method_sha256'], hashlib.sha256(Path(s.__file__).read_bytes()).hexdigest())
        self.assertFalse(report['independent_holdout'])
        self.assertTrue(all(v is None for v in report['unavailable'].values()))
        for h in s.HORIZONS:
            result = report['horizons_minutes'][str(h)]
            self.assertEqual(len(result['pooled']), 4)
            for m in result['pooled'].values():
                self.assertEqual(m['n'], 24*(369//h))
                self.assertEqual(sum(m['support']), m['n'])
                self.assertEqual(sum(m['calls']), m['n'])
