import unittest,tempfile
from pathlib import Path
from review import assess,dossier,verify,filehash
L={f'L{i}':'PASS' for i in range(1,6)}
G={f'G{i:02}':'PASS' for i in range(1,16)}
class T(unittest.TestCase):
 def test_actual(self):
  a=dossier();self.assertEqual(a['packages'],11);self.assertGreater(len(a['findings']),0);self.assertFalse(a['decision']['independent_acceptance'])
 def test_no_self_certification(self):self.assertEqual(assess(L,G,[],[])['status'],'BLOCKED')
 def test_fake_review(self):self.assertRaises(ValueError,assess,L,G,[],[{'role':'quality','approved':True}])
 def test_fake_disposition(self):self.assertRaises(ValueError,assess,L,G,[{'status':'CLOSED','disposition':'approved'}],[])
 def test_missing_level(self):self.assertRaises(ValueError,assess,{},G,[],[])
 def test_missing_gate(self):self.assertRaises(ValueError,assess,L,{},[],[])
 def test_open_finding(self):self.assertEqual(assess(L,G,[{'status':'OPEN_UNREVIEWED','disposition':None}],[])['open_findings'],1)
 def test_drift(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a';p.write_text('a');h=filehash(p);self.assertEqual(verify(Path(d),{'a':h}),1);p.write_text('b');self.assertRaises(ValueError,verify,Path(d),{'a':h})
 def test_escape(self):
  with tempfile.TemporaryDirectory() as d:self.assertRaises(ValueError,verify,Path(d),{'../a':'x'})
