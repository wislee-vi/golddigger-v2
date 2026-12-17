import unittest
from select_model import probabilities,structural,fit,contextual
class T(unittest.TestCase):
 def test_prior(self):self.assertAlmostEqual(sum(probabilities([0,1,0],(0,1),strength=2)),1)
 def test_structural(self):self.assertTrue(structural('ML04',{'prices':[100,101]}));self.assertFalse(structural('ML03',{'prices':[100,101]}))
 def test_overlap(self):self.assertRaises(ValueError,fit,'ML01',[{'matured':100}],[{'t':100}])
 def test_context(self):self.assertEqual(len(contextual({'x':[.01]*20})),5)
 def test_selection_determinism(self):
  rows=[{'t':i*100,'matured':i*100+20,'x':[.01+(i%2)*.001]*20,'prices':[100,99],'labels':{'ML04':i%2}} for i in range(30)];a=fit('ML04',rows[:20],rows[20:]);b=fit('ML04',rows[:20],rows[20:]);self.assertEqual(a[0],b[0]);self.assertEqual(a[4],b[4]);self.assertEqual(a[1](rows[-1]),b[1](rows[-1]))
