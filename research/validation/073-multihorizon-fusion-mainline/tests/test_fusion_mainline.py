import unittest
from fusion_mainline import run,H
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.r=run()
 def test_inventory(self):self.assertEqual(set(self.r['reports'])|set(self.r['blocked']),set(map(str,H)))
 def test_distributions(self):
  for h,v in self.r['decision']['fused_views'].items():self.assertAlmostEqual(sum(v['probabilities']),1);self.assertEqual(int(h),v['horizon_minutes'])
 def test_paired_scores(self):
  for r in self.r['reports'].values():self.assertEqual(len({v['n'] for v in r['scores'].values()}),1);self.assertFalse(r['independent_holdout'])
 def test_safety(self):self.assertEqual(self.r['decision']['action'],'WAIT');self.assertFalse(self.r['decision']['execution_allowed']);self.assertFalse(self.r['production_certified'])
 def test_journal(self):self.assertEqual(self.r['journal_events'],13+len(self.r['reports']))
