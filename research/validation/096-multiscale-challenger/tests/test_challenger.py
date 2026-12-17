import unittest,math
from challenger import vector,softmax,fit,summary
from train import sample
class T(unittest.TestCase):
 def test_causal(self):
  p={i:100+i*.1 for i in range(81)};a=vector(p);p[80]=50;self.assertEqual(vector(p),a);self.assertEqual(len(a),20)
 def test_gap(self):self.assertRaises(ValueError,vector,{60:100})
 def test_probability(self):self.assertAlmostEqual(sum(softmax([1000,999,-1000])),1)
 def test_overlap(self):
  p={i:100+i*.1 for i in range(81)};a=sample('2026-01-01',p);a['x']=vector(p);self.assertRaises(ValueError,fit,'ML01',[a],[a])
 def test_zero_acceptance(self):
  x=dict(accepted=False,y=1,pred=0,majority=1,loss=1,prior_loss=.5,brier=1,prior_brier=.5);self.assertIsNone(summary([x])['accepted_accuracy'])
