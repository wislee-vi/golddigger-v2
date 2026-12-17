import unittest,numpy as np
from thresholds import decisions,choose
class T(unittest.TestCase):
 def test_cusum(self):self.assertEqual(decisions('ML04',[[.1,.9],[.1,.9]],[.49,.5],.65).tolist(),[-1,1])
 def test_bear_positive_only(self):self.assertEqual(decisions('ML03',[[.9,.1],[.3,.7]],[0,0],.65).tolist(),[-1,1])
 def test_invalid_probability(self):self.assertEqual(decisions('ML02',[[float('nan'),float('nan')]],[0],.65).tolist(),[-1])
 def test_majority_only(self):self.assertIsNone(choose('ML02',np.tile([.9,.1],(8,1)),np.zeros(8),np.zeros(8,dtype=int),0))
 def test_planted(self):self.assertIsNotNone(choose('ML02',np.tile([[.1,.9],[.9,.1]],(4,1)),np.zeros(8),np.tile([1,0],4),0))
