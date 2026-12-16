import unittest,tempfile,json
from pathlib import Path
from mainline import smoke,check_manifest
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.r=smoke()
 def test_sources(self):self.assertEqual(self.r['source_count'],4)
 def test_native(self):self.assertEqual((self.r['native_count'],self.r['native_abstentions'],self.r['frames']),(12,12,8))
 def test_feedback(self):self.assertEqual((self.r['pending_before_maturity'],self.r['matured_after'],self.r['journal_events']),(1,1,14))
 def test_authority(self):self.assertFalse(self.r['decision_authority']);self.assertFalse(self.r['production_certified'])
 def test_manifest_rejects_change(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.json';p.write_text(json.dumps({'validation/063-causal-feature-store/features.py':'0'*64}))
   with self.assertRaises(ValueError):check_manifest(p)
