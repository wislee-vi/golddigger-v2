import unittest
from native import CLOCKS,H,metrics
from train import sample,typed
class T(unittest.TestCase):
 def test_clocks(self):self.assertTrue(all(b-a>H for a,b in zip(CLOCKS,CLOCKS[1:])));self.assertLess(CLOCKS[-1]+H,375)
 def test_typed_causality(self):
  p={i:100+i*.01 for i in range(375)}
  for i in CLOCKS:
   s=sample('2026-08-01',p,i);a,y=typed('ML01',s);self.assertEqual(a.history[-1][0],s['t']);self.assertEqual(y.matured-s['t'],H);p[i+H]=70;b,_=typed('ML01',sample('2026-08-01',p,i));self.assertEqual(a,b)
 def test_no_false_accuracy(self):
  r=metrics('ML03',[{'prediction':None,'label':1,'majority':0}]);self.assertIsNone(r['accuracy']);self.assertEqual(r['per_class']['1']['recall'],0)
 def test_majority(self):
  r=metrics('ML02',[{'prediction':'no','label':'no','majority':'no'},{'prediction':'no','label':'yes','majority':'no'}]);self.assertEqual(r['accuracy'],.5);self.assertEqual(r['majority_accuracy_same_accepted'],.5);self.assertEqual(r['per_class']['yes']['recall'],0)
