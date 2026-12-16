import unittest
from fusion import fit_fusion,evaluate,mix
from tiered import archived_days,feature
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.days=archived_days();cls.f=fit_fusion(cls.days,15)
 def test_distribution(self):
  day=self.f.model.evaluation_dates[0];p=self.f.predict(day,feature(self.days[day],60));self.assertAlmostEqual(sum(p),1)
 def test_evaluation(self):
  r=evaluate(self.f,self.days);self.assertEqual(len({v['n'] for v in r['scores'].values()}),1);self.assertFalse(r['decision_authority']);self.assertFalse(r['promotion'])
 def test_no_leakage(self):
  d=dict(self.days);day=self.f.model.evaluation_dates[0];d[day]={i:v*1.01 for i,v in d[day].items()};self.assertEqual(fit_fusion(d,15).fusion_sha256,self.f.fusion_sha256)
 def test_holdout(self):
  with self.assertRaises(ValueError):self.f.predict('2026-11-25',(0,0,0,0))
 def test_invalid_probability(self):
  with self.assertRaises(ValueError):mix({'classical':(1,1,1),'fidelity':(1,0,0)},.5)
