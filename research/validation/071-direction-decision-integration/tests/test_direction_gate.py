import unittest
from direction_gate import smoke,compare
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.r=smoke()
 def test_horizons(self):self.assertEqual(set(self.r['views']),{'5','15','30','60','120'})
 def test_journal(self):self.assertEqual(self.r['journal_events'],18)
 def test_wait(self):self.assertEqual(self.r['action'],'WAIT');self.assertFalse(self.r['execution_allowed']);self.assertFalse(self.r['risk_approved'])
 def test_not_calibrated_fusion(self):self.assertFalse(self.r['fusion_calibrated'])
 def test_authority_reject(self):
  with self.assertRaises(ValueError):compare({'decision_authority':True},[])
