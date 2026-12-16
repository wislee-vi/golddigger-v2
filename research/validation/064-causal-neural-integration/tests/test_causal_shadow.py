import unittest
from datetime import datetime
from features import IST
from causal_shadow import CausalShadow, context
from neural_fabric import Journal

T=int(datetime(2026,12,11,9,15,tzinfo=IST).timestamp())
def bars(n):
    return [(T+60*i,100+i,102+i,99+i,101+i) for i in range(n)]

class Integration(unittest.TestCase):
    def setUp(self):
        self.j=Journal(':memory:',24)
        self.p=CausalShadow(self.j)
    def tearDown(self): self.j.close()
    def test_native_and_features(self):
        r=self.p.synthetic('one',bars(70),T+61*60,T+61*60)
        self.assertEqual((r['native_count'],r['abstentions']),(12,12))
        self.assertTrue(r['context']['contiguous_61'])
        self.assertEqual(r['context']['bars']['1']['close'],161)
        self.assertFalse(r['decision_authority'])
        events=list(self.j.replay(datetime.fromtimestamp(T+61*60,IST).isoformat()))
        self.assertEqual(len(events),12)
        self.assertTrue(all(e['payload']['context']['prefix_sha256']==r['context']['prefix_sha256'] for e in events))
    def test_future_excluded(self):
        self.assertEqual(context(bars(70),T+61*60),context(bars(61),T+61*60))
    def test_gap_uncertain(self):
        r=self.p.synthetic('gap',bars(61)[1:],T+61*60,T+61*60)
        self.assertEqual(r['context']['missing_minutes'],1)
        self.assertEqual(r['context']['routing']['regimes'],('uncertain',))
    def test_no_previous_session_fallback(self):
        r=context([(t-86400,o,h,l,c) for t,o,h,l,c in bars(61)],T+61*60)
        self.assertEqual(r['closed_bars'],0)
        self.assertIsNone(r['bars']['1'])
    def test_conflict_and_retry(self):
        a=bars(61); ts=T+61*60
        self.assertTrue(self.p.synthetic('same',a,ts,ts)['committed'])
        self.assertFalse(self.p.synthetic('same',a,ts,ts)['committed'])
        a[0]=(T,100,103,99,102)
        with self.assertRaises(ValueError):self.p.synthetic('same',a,ts,ts)
        self.assertEqual(self.j.db.execute('select count(*) from events').fetchone()[0],12)
    def test_capacity_atomic(self):
        self.j.max_events=11
        with self.assertRaises(OverflowError):self.p.synthetic('full',bars(61),T+61*60,T+61*60)
        self.assertEqual(self.j.db.execute('select count(*) from events').fetchone()[0],0)
    def test_duplicate_and_receipt(self):
        with self.assertRaises(ValueError):context(bars(61)+bars(1),T+61*60)
        with self.assertRaises(ValueError):self.p.synthetic('bad',bars(61),T+61*60,T)
    def test_genuine_archive_diagnostic(self):
        ts=T+75*60
        r=self.p.retrospective('archive',ts,ts)
        self.assertEqual(r['context']['closed_bars'],75)
        self.assertEqual(r['context']['mode'],'retrospective')
        self.assertFalse(r['context']['point_in_time_verified'])
        self.assertEqual(r['abstentions'],12)
