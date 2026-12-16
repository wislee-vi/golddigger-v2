from datetime import datetime, timedelta
from types import SimpleNamespace as Record
from unittest import TestCase

from neural_advanced import fit, compare, decide, scores, shifted
from neural_advanced.ensemble import IST, MIN, distance

BASE = datetime(2025, 1, 1, tzinfo=IST)
KEY = 'a'*64
DAY = timedelta(days=1)


def feature(i, x=0., minute=0):
    t = BASE+i*DAY+(600+minute)*MIN
    return Record(end=t, timestamp=t, vector=(x,)*5, instrument='NIFTY', candidate_hash=KEY)


def row(i, value=.01, h=5, x=0.):
    f = feature(i, x)
    return Record(features=f, horizon=h, action='direction', event='move', value=value,
                  source_hash='b'*64, available_at=f.end+h*MIN)


def study(rows=None, h=5, kernel='euclidean'):
    if rows is None:
        rows = tuple(row(i, h=h) for i in range(51))
    return fit(rows, h, KEY, BASE+39*DAY, BASE+51*DAY, kernel)


class Research(TestCase):
    def test_purge(self):
        rows = tuple(row(i) for i in range(51))
        rows[0].available_at = BASE+38*DAY
        rows[39].available_at = BASE+50*DAY
        m = study(rows)
        self.assertEqual((len(m.train), len(m.calibration)), (37, 10))
        self.assertEqual(m, study(rows[::-1]))
        with self.assertRaises(ValueError):
            study(rows+(row(51),))
        with self.assertRaises(ValueError):
            m.predict(feature(50))

    def test_invalid(self):
        for r in (row(0, float('nan')), row(0, h=15), row(0, x=float('inf'))):
            with self.assertRaises(ValueError):
                study((r,))
        for field, value in [('available_at', BASE), ('event', 'missing')]:
            r = row(0)
            setattr(r, field, value)
            with self.assertRaises(ValueError):
                study((r,))
        for rows in ((row(0),)*2, (row(0),)*4097):
            with self.assertRaises(ValueError):
                study(rows)

    def test_predictions(self):
        m = study()
        out = m.predict(feature(51))
        self.assertEqual(out['sessions'], 32)
        self.assertAlmostEqual(sum(out['probabilities']), 1)
        self.assertFalse(out['abstain'])
        self.assertEqual(out['quantiles'], (.01,)*3)
        self.assertEqual(m.predict(feature(51, .1))['reason'], 'out_of_distribution')
        self.assertEqual(m.predict(feature(65))['reason'], 'expired_model')
        self.assertTrue(study((row(1),)).predict(feature(51))['abstain'])
        mixed = study(tuple(row(i, (-.01, 0, .01)[i%3]) for i in range(51)))
        self.assertEqual(mixed.predict(feature(51))['reason'], 'uncertain')

    def test_drift(self):
        self.assertTrue(shifted((0.,)*10, (.01,)*10))
        m = study(tuple(row(i, x=.001 if i >= 39 else 0.) for i in range(51)))
        self.assertEqual(m.predict(feature(51))['reason'], 'drift')

    def test_scores(self):
        s = scores((((.5, .5, 0), 1),))
        self.assertEqual(s['brier'], .5)
        self.assertEqual(s['ece'], .5)
        with self.assertRaises(ValueError):
            scores((((.8, .8, 0), 0),))

    def test_comparison(self):
        self.assertAlmostEqual(distance((0.,), (1.,), 'fidelity'), 2**-.5)
        a, b = study(), study(kernel='fidelity')
        result = compare(a, b, (row(51),), BASE+52*DAY)
        self.assertEqual(result['status'], 'human_approval_required')
        self.assertEqual(result['scores']['prior']['n'], 1)
        with self.assertRaises(ValueError):
            compare(a, b, (row(51),), row(51).available_at)
        with self.assertRaises(ValueError):
            compare(a, study(h=15, kernel='fidelity'), (row(51),), BASE+52*DAY)

    def test_dynamic(self):
        a = study()
        b = study(tuple(row(i, -.01, 15) for i in range(51)), 15)
        q = feature(51)
        self.assertEqual(decide((a,b), q, allowed=True).reason, 'conflict')
        self.assertEqual(decide((a,), q, allowed=None).reason, 'veto')
        first = decide((a,), q, allowed=True)
        self.assertEqual(first.direction, 'up')
        with self.assertRaises(ValueError):
            decide((a,), q, allowed=True, previous=first)
        veto = decide((a,), feature(51, minute=1), allowed=False, previous=first)
        self.assertEqual(decide((a,), feature(51, minute=2), allowed=True,
                                previous=veto).reason, 'cooldown')

    def test_stale_and_session_dedup(self):
        extra = row(37)
        extra.features = feature(37, minute=1)
        extra.available_at += MIN
        m = study(tuple(row(i) for i in range(51))+(extra,))
        evidence = m.predict(feature(51))['evidence']
        self.assertEqual(len({t.date() for t, _, _ in evidence}), 32)
        self.assertEqual(m.predict(feature(64))['reason'], 'stale_calibration')
