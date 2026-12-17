import unittest,json,copy
from pathlib import Path
from acceptance import review,wilson
class T(unittest.TestCase):
 def setUp(self):self.x=json.loads(Path('/var/lib/gdv2-test/093-native/report.json').read_text())
 def test_blocked(self):
  r=review(self.x);self.assertFalse(r['production_certified']);self.assertEqual(len(r['models']),4);self.assertIn('no_improvement_over_training_majority_on_accepted_rows',r['models']['ML02']['blockers'])
 def test_misaligned(self):self.x['models']['ML02']['baseline']['predictions'].reverse();self.assertRaises(ValueError,review,self.x)
 def test_counts(self):self.x['models']['ML02']['challenger']['accepted']+=1;self.assertRaises(ValueError,review,self.x)
 def test_leak(self):self.x['splits']['calibration'][0]=self.x['splits']['train'][0];self.assertRaises(ValueError,review,self.x)
 def test_authority(self):self.x['promotion']=True;self.assertRaises(ValueError,review,self.x)
 def test_ci(self):self.assertIsNone(wilson(0,0));a,b=wilson(6,9);self.assertLess(a,6/9);self.assertGreater(b,6/9)
