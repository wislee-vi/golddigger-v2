import unittest
from datetime import datetime
from experience import experiences,IST
class Tests(unittest.TestCase):
 def rows(self):
  t=int(datetime(2026,1,1,9,15,tzinfo=IST).timestamp()); return [[t+i*60,100+i,100+i,100+i,100+i] for i in range(375)]
 def test_maturity(self):
  e=list(experiences(self.rows())); self.assertTrue(e); self.assertTrue(all(x['label_maturity']-x['feature_asof']==60*x['horizon'] for x in e))
 def test_gap(self): self.assertEqual(list(experiences(self.rows()[:-1])),[])
 def test_duplicate(self):
  r=self.rows()
  with self.assertRaises(ValueError): list(experiences(r+[r[0]]))
 def test_direction(self): self.assertTrue(all(x['direction']==1 for x in experiences(self.rows())))
 def test_classification(self): self.assertTrue(all(not x['point_in_time_verified'] and x['mode']=='retrospective' for x in experiences(self.rows())))
