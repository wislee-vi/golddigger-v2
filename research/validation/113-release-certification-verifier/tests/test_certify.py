import unittest,tempfile
from pathlib import Path
from certify import decision,evaluate,verify,filehash
F={'accepted_forward_sessions':0,'accepted_forward_trades':0,'accepted_forward_flag_sessions':0,'execution_authority':False,'production_certified':False,'independent_review':False}
L={'L1':'PARTIAL','L2':'PARTIAL','L3':'PARTIAL','L4':'BLOCKED','L5':'BLOCKED'}
class T(unittest.TestCase):
 def test_current(self):
  a=evaluate();self.assertEqual(a['work_packages_verified'],7);self.assertEqual(a['gates_passed'],0);self.assertEqual(len(a['gates']),15)
 def test_refusal(self):
  a=decision(True,F,L);self.assertEqual(a['decision'],'NO_GO');self.assertFalse(a['execution_authority'])
 def test_counter_bypass(self):
  a=decision(True,dict(F,accepted_forward_sessions=30,accepted_forward_trades=50,accepted_forward_flag_sessions=30),{k:'PASS' for k in L});self.assertEqual(a['gates_passed'],0);self.assertFalse(a['production_certified'])
 def test_fake_approval(self):self.assertRaises(ValueError,decision,True,dict(F,independent_review=True),L)
 def test_missing_evidence(self):self.assertRaises(ValueError,decision,False,F,L)
 def test_invalid_count(self):self.assertRaises(ValueError,decision,True,dict(F,accepted_forward_sessions=-1),L)
 def test_bool_count(self):self.assertRaises(ValueError,decision,True,dict(F,accepted_forward_sessions=True),L)
 def test_missing_level(self):self.assertRaises(ValueError,decision,True,F,{'L1':'PASS'})
 def test_hash(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a';p.write_text('x');h=filehash(p);self.assertEqual(verify(d,{'a':h}),1);p.write_text('y');self.assertRaises(ValueError,verify,d,{'a':h})
 def test_path_escape(self):
  with tempfile.TemporaryDirectory() as d:self.assertRaises(ValueError,verify,d,{'../a':'a'*64})
