import unittest,tempfile
from integrated import scenario,gate,check_sources,actual
class T(unittest.TestCase):
 def test_sources(self):self.assertEqual(len(check_sources()),64)
 def test_actual(self):
  a=actual();self.assertEqual(a['decision']['action'],'WAIT');self.assertTrue(a['model_reproduced'])
 def test_normal(self):
  with tempfile.TemporaryDirectory() as d:
   a=scenario(d);self.assertEqual(a['ledger']['positions']['fixture-ce']['qty'],5);self.assertEqual(a['checkpoints'],3);self.assertFalse(a['decision']['execution_authority'])
 def test_bad_depth(self):
  with tempfile.TemporaryDirectory() as d:
   a=scenario(d,True);self.assertEqual(a['provider_status'],'quarantined_invalid_depth');self.assertEqual(a['ledger']['events'],0)
 def test_duplicate_restart(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(scenario(d),scenario(d))
 def test_advisory_inert(self):
  with tempfile.TemporaryDirectory() as d:
   a=scenario(d);self.assertEqual(a,scenario(d,advisory={'action':'BUY'}))
 def test_missing(self):self.assertEqual(len(gate(None,None,None,None,None)['reasons']),6)
 def test_no_authority(self):
  a=gate('independently_authenticated_current_depth','independently_accepted','independently_reconciled','independently_reconciled','independent_approval');self.assertEqual(a['reasons'],['research_only']);self.assertFalse(a['execution_authority'])
