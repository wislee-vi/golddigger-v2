import unittest,tempfile,shutil
from pathlib import Path
from cycle import verify,V
class Marker(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)/'059-regime-router';shutil.copytree(V/self.p.name,self.p)
  for f in self.p.rglob('*'):
   if f.is_dir():f.chmod(0o700)
   elif f.is_file():f.chmod(0o600)
  self.p.chmod(0o700)
 def test_registered_marker(self):self.assertEqual(verify(self.p),'209762eb937bbe2b092bbc024a1679cbd2ef72ba931c2915af807643aa4ef695')
 def test_changed_marker(self):
  (self.p/'.event-ready').write_text('changed');self.assertRaises(ValueError,verify,self.p)
 def test_unknown_file(self):
  (self.p/'.other').write_text('x');self.assertRaises(ValueError,verify,self.p)
 def test_source_tamper(self):
  (self.p/'regimes.py').write_text('changed');self.assertRaises(ValueError,verify,self.p)
 def test_missing_marker(self):
  (self.p/'.event-ready').unlink();self.assertRaises(ValueError,verify,self.p)
 def test_manifest_tamper(self):
  (self.p/'snapshot-sha256.json').write_text('{}');self.assertRaises(ValueError,verify,self.p)
