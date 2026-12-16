import json
import math
import unittest
from pathlib import Path

from model_validation import study as s


class Validation(unittest.TestCase):
    def test_boundaries(self):
        days = s.sessions('nifty', s.read('manifest', s.MANIFEST)['nifty'])
        plan = s.partitions([d for d in days if len(days[d]) == 375])
        seen = plan['seen_descriptive']
        dates = sorted(s.flatten(seen.values()))
        self.assertEqual(s.partitions(dates), plan)
        self.assertEqual(seen['evaluation'][0], s.CUTOFF)
        evaluations = []
        for f in plan['development'] + [seen]:
            groups = [f[k] for k in ('train', 'tune', 'calibration', 'evaluation')]
            for a, gap, b in zip(groups, f['purge'], groups[1:]):
                self.assertLess(max(a), gap)
                self.assertLess(gap, min(b))
            self.assertLess(max(f['calibration']), s.CUTOFF)
            evaluations.extend(f['evaluation'])
        self.assertEqual(len(set(evaluations)), 37)

    def test_maturity_and_features(self):
        day = dict.fromkeys(range(375), 100.)
        self.assertEqual([len(list(s.examples(day, h))) for h in s.HORIZONS],
                         [73, 24, 12, 6, 3])
        x, y = next(s.examples(day, 5))
        self.assertEqual(y, 2)
        day[10] = 101.
        self.assertEqual(next(s.examples(day, 5)), (x, 0))
        del day[10]
        self.assertEqual(next(s.examples(day, 5)), ((0., 0., 0., 75/375), 2))

    def test_scores(self):
        r = s.score([((.1, .1, .8), y) for y in (0, 1, 2, 2)])
        self.assertEqual(r['balanced_accuracy'], 1/3)
        self.assertEqual(r['abstention'], 1)
        self.assertEqual(r['accuracy'], .5)
        self.assertIsNone(s.score([((.1, .1, .8), 2)])['balanced_accuracy'])

    def test_fits(self):
        self.assertAlmostEqual(s.fidelity([0], [math.pi/2]), 0)
        self.assertEqual(s.fidelity([1], [1]), 1)
        rows = [((float(i),)*4, i) for i in range(3)]*5
        for model, settings in s.fit(rows, rows, rows).values():
            p = model((1.,)*4)
            self.assertAlmostEqual(sum(p), 1)
            self.assertTrue(all(0 < v < 1 for v in p))
            losses = settings['tuning_log_loss']
            self.assertEqual(losses[settings['selected']], min(losses.values()))

    def test_saved_results(self):
        report = json.loads((Path(__file__).resolve().parents[1] / 'MODEL-RESULTS.json').read_text())
        plan = report['partitions']
        for h in s.HORIZONS:
            result = report['horizons_minutes'][str(h)]
            per_day = 369 // h
            for section, n in [('development', 24), ('seen_descriptive', 13)]:
                for model in ('majority', 'logistic', 'fidelity'):
                    r = result[section][model]
                    self.assertEqual(sum(r['support']), per_day*n)
                    self.assertEqual(sum(r['calls']), r['n'])
                    self.assertAlmostEqual(r['abstention'] + r['directional_coverage'], 1)
            for fold, scored in zip(plan['development'], result['folds'], strict=True):
                self.assertEqual(scored['counts']['train'], len(fold['train'])*per_day)
                self.assertEqual(scored['logistic']['n'], 8*per_day)

    def test_snapshot(self):
        with self.assertRaises(ValueError):
            s.read('manifest', 'wrong')
        manifest = s.read('manifest', s.MANIFEST)
        days = s.sessions('nifty', manifest['nifty'])
        self.assertEqual(sum(len(day) == 375 for day in days.values()), 69)
