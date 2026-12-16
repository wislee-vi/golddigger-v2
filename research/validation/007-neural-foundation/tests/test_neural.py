"""Entirely synthetic examples. No files, feeds or actual sessions."""
from dataclasses import replace
from datetime import datetime, timedelta
from unittest import TestCase

from neural.evidence import Bar, Features, Outcome, direction_label, IST, MINUTE, HORIZONS
from neural.model import Model, Memory, compare
from neural.proposals import Queue

T = datetime(2025, 3, 20, 11, tzinfo=IST)
H = 'a'*64
CE = 'NIFTY:2025-03-27:22000:CE:50'
PE = CE.replace('CE', 'PE')
M = Model(minimum=3)


def frame(days=0, name='NIFTY', t=T, jump=0):
    end = t - timedelta(days=days)
    bars = tuple(Bar(name, end-i*MINUTE, end-i*MINUTE, 100+(jump if not i else 0), H)
                 for i in reversed(range(6)))
    return Features(bars, end, H)


def move(i, change=1, h=5):
    f = frame(i)
    end = f.maturity(h)
    return direction_label(f, Bar('NIFTY', end, end, 100+change, H), h)


def path(i, event='target', value=10):
    f = frame(i, CE)
    return Outcome(f, 5, f.maturity(5), H, 'enter', event, value)


class Tests(TestCase):
    def test_point_in_time(self):
        f = frame()
        for kwargs in (dict(timestamp=T+MINUTE), dict(timestamp=T-MINUTE),
                       dict(timestamp=T.replace(tzinfo=None)), dict(bars=f.bars[:-1]),
                       dict(bars=f.bars[::-1]), dict(bars=(*f.bars[:-1], frame(name=CE).bars[-1])),
                       dict(bars=(*f.bars[:-1], replace(f.bars[-1], available_at=T+MINUTE)))):
            with self.assertRaises(ValueError):
                replace(f, **kwargs)
        for value in (float('nan'), float('inf'), 0, True):
            with self.assertRaises(ValueError):
                replace(f.bars[0], close=value)

    def test_maturity(self):
        with self.assertRaises(ValueError):
            frame(t=T.replace(hour=15)).maturity(60)
        with self.assertRaises(ValueError):
            replace(move(1), available_at=frame(1).end)
        with self.assertRaises(ValueError):
            direction_label(frame(), frame().bars[-1], 5)
        with self.assertRaises(ValueError):
            replace(path(1), event='move')

    def test_horizons(self):
        for h in HORIZONS:
            rows = tuple(move(i, x, h) for i, x in enumerate((1, -1, 0, 2), 1))
            r = Memory(rows, M).estimate(frame(), h)
            self.assertEqual(r['probabilities'], dict(up=.5, down=.25, range=.25))
            self.assertTrue(r['abstain'])
            self.assertAlmostEqual(r['expected'], .005)

    def test_strict_cutoff_and_partition(self):
        base = (move(1), move(2), move(3))
        extra = (move(-1), move(0), replace(move(4), available_at=T),
                 replace(move(5), features=replace(frame(5), candidate_hash='b'*64)),
                 move(6, h=15), path(7))
        a = Memory(base, M).estimate(frame(), 5)
        self.assertEqual(a, Memory(extra+base[::-1], M).estimate(frame(), 5))
        self.assertFalse(a['abstain'])

    def test_independent_support(self):
        other = replace(move(1), features=frame(1, t=T-MINUTE))
        r = Memory((move(1), other, move(2)), M).estimate(frame(), 5)
        self.assertEqual(r['sessions'], 2)
        self.assertIsNone(r['probabilities'])
        with self.assertRaises(ValueError):
            Memory((move(1), move(1, -1)))

    def test_abstention(self):
        mem = Memory(tuple(move(i) for i in (16, 17, 18)), M)
        self.assertEqual(mem.estimate(frame(), 5)['reason'], 'stale_history')
        self.assertEqual(mem.estimate(frame(jump=50), 5)['reason'], 'out_of_distribution')
        self.assertEqual(Memory((), M).estimate(frame(), 5)['reason'], 'low_support')

    def test_fidelity_and_limits(self):
        m = replace(M, kernel='fidelity')
        self.assertEqual(m.distance((0,)*5, (0,)*5), 0)
        self.assertAlmostEqual(m.distance((0,), (1,)), .5**.5)
        with self.assertRaises(ValueError):
            Memory((move(1),)*4097)
        for kwargs in (dict(neighbors=129), dict(radius=float('nan')), dict(minimum=1)):
            with self.assertRaises(ValueError):
                replace(M, **kwargs)

    def test_cost_tail_and_replay(self):
        mem = Memory((path(1), path(2, 'stop', -4), path(3, 'neither', 3)), M)
        args = (frame(name=CE), 5, 'enter')
        r = mem.estimate(*args, cost=1, risk=2)
        self.assertEqual(r, mem.estimate(*args, cost=1, risk=2))
        with self.assertRaises(ValueError):
            mem.estimate(*args, risk=2)
        self.assertLess(r['intervals']['stop'][0], 1/3)
        self.assertGreater(r['intervals']['stop'][1], 1/3)
        self.assertEqual(r['expected_r'], 1)
        self.assertEqual(r['cvar95'], 5)
        self.assertEqual(r['var95'], 5)
        self.assertEqual(r['downside'], 1/3)
        self.assertEqual(sum(r['probabilities'].values()), 1)
        self.assertEqual(r['reason'], 'nonpositive_lower_bound')
        self.assertEqual(mem.estimate(*args, cost=3, risk=2)['expected'], 0)
        with self.assertRaises(ValueError):
            mem.estimate(*args, cost=-1, risk=2)

    def test_missing_and_ambiguous(self):
        rows = (path(1), path(2), path(3), path(4, 'missing', None),
                path(5, 'ambiguous', None))
        r = Memory(rows, M).estimate(frame(name=CE), 5, 'enter', cost=0, risk=1)
        self.assertEqual(r['reason'], 'unresolved_paths')
        self.assertEqual(r['excluded']['missing'], 1)
        self.assertEqual(r['excluded']['ambiguous'], 1)

    def test_veto_and_identity(self):
        mem = Memory((path(1), path(2), path(3)), M)
        options = ((frame(name=CE), 'enter', False, 1, 2),
                   (frame(name=PE), 'enter', True, 1, 2))
        res = compare(mem, 5, options)
        self.assertEqual(res['flat'], 0)
        self.assertEqual(res[CE, 'enter']['reason'], 'veto')
        self.assertEqual(res[PE, 'enter']['sessions'], 0)
        self.assertEqual(compare(mem, 5, options, position=CE)[PE, 'enter']['reason'], 'veto')

    def test_proposal_budget(self):
        q = Queue()
        for k in (4, 5, 6):
            self.assertEqual(q.propose(T, M, 'neighbors', k, H).status, 'review_pending')
        for key, value in (('neighbors', 7), ('risk', 2), ('neighbors', 4)):
            with self.assertRaises(ValueError):
                q.propose(T, M, key, value, H)
        self.assertEqual(M.neighbors, 32)
        q.propose(T+timedelta(days=1), M, 'neighbors', 7, H)
        with self.assertRaises(ValueError):
            q.propose(T, M, 'neighbors', 8, H)

    def test_position_alternatives(self):
        for action in ('hold', 'exit', 'tighten', 'handover'):
            rows = tuple(replace(path(i), action=action) for i in (1, 2, 3))
            mem = Memory(rows, M)
            alternatives = ((frame(name=CE), action, True, 2, 5),)
            r = compare(mem, 5, alternatives, position=CE)
            self.assertNotIn('flat', r)
            self.assertEqual(r[CE, action]['expected'], 8)
            self.assertEqual(compare(mem, 5, alternatives)[CE, action]['reason'], 'veto')
