import unittest
from valuation_gate import smoke,unavailable
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.r=smoke()
 def test_missing_data(self):self.assertEqual(self.r['retrospective']['valuation']['reason'],'missing_snapshot');self.assertEqual(self.r['retrospective']['action'],'WAIT')
 def test_valuation(self):self.assertEqual(self.r['synthetic']['valuation_reason'],'under');self.assertEqual(self.r['synthetic']['scenario_sessions'],20)
 def test_scenario_veto(self):self.assertEqual(self.r['synthetic']['scenario_reason'],'risk_veto')
 def test_risk_veto(self):self.assertFalse(self.r['synthetic']['risk_approved']);self.assertFalse(self.r['synthetic']['plan_present'])
 def test_no_fill(self):self.assertIsNone(self.r['synthetic']['net_estimate']);self.assertFalse(self.r['synthetic']['executable_fill'])
 def test_authority(self):
  with self.assertRaises(ValueError):unavailable({'execution_allowed':True})
