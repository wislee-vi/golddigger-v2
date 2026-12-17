import unittest,tempfile
from pathlib import Path
from provenance import verify,file_hash,split_manifest,same_result,digest
class T(unittest.TestCase):
 def test_pin(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x';p.write_text('a');pins={'x':file_hash(p)};self.assertTrue(verify(d,pins));p.write_text('b');self.assertRaises(ValueError,verify,d,pins)
 def test_escape(self):
  with tempfile.TemporaryDirectory() as d:self.assertRaises(ValueError,verify,d,{'../x':'a'})
 def test_symlink(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x';p.write_text('a');(Path(d)/'y').symlink_to(p);self.assertRaises(ValueError,verify,d,{'y':file_hash(p)})
 def row(self,t):return [{'t':t,'matured':t+20,'day':str(t)}]
 def test_split(self):self.assertEqual(split_manifest(self.row(1),self.row(100),self.row(200))['train']['rows'],1)
 def test_overlap(self):self.assertRaises(ValueError,split_manifest,self.row(1),self.row(40),self.row(200))
 def test_duplicate(self):self.assertRaises(ValueError,split_manifest,self.row(1)*2,self.row(100),self.row(200))
 def test_result(self):self.assertTrue(same_result({'p':[.1,.9]},{'p':[.1,.9]}));self.assertRaises(ValueError,same_result,{'p':[.1,.9]},{'p':[.2,.8]})
 def test_finite(self):self.assertRaises(ValueError,digest,{'a':float('nan')})
