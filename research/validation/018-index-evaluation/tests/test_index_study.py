import json
import math
import unittest
from pathlib import Path

from evaluation import index_study as s


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = s.sessions('nifty', s.read('manifest', s.MANIFEST)['nifty'])
        cls.day = next(iter(cls.data.values()))

    def test_closed_window(self):
        x, y = next(s.examples(self.day, 5))
        self.assertEqual(x, tuple(self.day[j]/self.day[j-1]-1 for j in range(1, 6)))
        self.assertEqual(next(s.examples(dict(list(self.day.items())[:11]), 5)), (x, y))
        self.assertEqual(list(s.examples(dict(list(self.day.items())[:10]), 5)), [])
        for missing in range(11):
            window = dict(list(self.day.items())[:11])
            del window[missing]
            self.assertFalse(list(s.examples(window, 5)))

    def test_horizons_and_embargo(self):
        dates = [d for d in self.data if len(self.data[d]) == 375]
        folds = s.split(dates)
        self.assertEqual(sum(folds.values(), []), dates)
        self.assertEqual(list(map(len, folds.values())), [41,1,13,1,13])
        for h in (5,15,30,60,120):
            self.assertEqual(len(list(s.examples(self.day,h))), 369//h)
        with self.assertRaises(ValueError):
            s.split(dates[::-1])

    def test_overlap_and_scores(self):
        rows = list(s.examples(self.day, 5))
        a = s.angles(rows[0][0])
        self.assertEqual(s.fidelity(a, a), 1)
        for model in s.fit(rows).values():
            self.assertAlmostEqual(sum(model(rows[0][0])), 1)
        metrics = s.score([((.25,.25,.5), j) for j in range(3)])
        self.assertEqual(metrics['balanced_accuracy'], 1/3)
        self.assertEqual(metrics['directional_coverage'], 0)
        self.assertAlmostEqual(metrics['log_loss'], 5*math.log(2)/3)
        self.assertAlmostEqual(metrics['brier'], (2*.875+.375)/3)

    def test_published_run(self):
        expected = json.loads((Path(__file__).resolve().parents[1]/'INDEX-RESULTS.json').read_text())
        actual = json.loads(json.dumps(s.run()))
        for data in (actual, expected):
            for h in data['horizons_minutes'].values():
                for name in ('majority','fidelity'):
                    for key in ('latency_us_median','latency_us_p95'):
                        self.assertGreater(h[name].pop(key), 0)
        self.assertEqual(actual, expected)
