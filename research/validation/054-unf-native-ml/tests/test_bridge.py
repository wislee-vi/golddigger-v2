import unittest,tempfile
from pathlib import Path
from neural_fabric import Journal
from ml_shadow import REGISTRY,Query
from native_ml_bridge import NativeBridge
T='2026-01-01T00:00:00+00:00'
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.j=Journal(Path(self.tmp.name)/'db'); self.b=NativeBridge(self.j)
 def tearDown(self): self.j.close(); self.tmp.cleanup()
 def test_all_native_routes(self):
  r=self.b.evaluate('c',{},T,T); self.assertEqual(set(r),set(REGISTRY)); self.assertEqual(len(list(self.j.replay(T))),12)
 def test_abstention_preserved(self):
  self.b.evaluate('c',{},T,T); self.assertTrue(all(e['payload']['abstained'] and not e['payload']['decision_authority'] for e in self.j.replay(T)))
 def test_lineage(self):
  self.b.evaluate('c',{},T,T); self.assertTrue(all(e['provenance']==REGISTRY[e['payload']['model_id']].sha256 for e in self.j.replay(T)))
 def test_repeat(self):
  self.b.evaluate('c',{},T,T); self.b.evaluate('c',{},T,T); self.assertEqual(len(list(self.j.replay(T))),12)
 def test_unknown(self):
  with self.assertRaises(ValueError): self.b.evaluate('c',{'ML99':None},T,T)
 def test_native_query(self):
  m=REGISTRY['ML01'].api; q=Query(10,10,m.Snapshot(1,10,tuple((5+i,100+i) for i in range(6))))
  r=self.b.evaluate('c',{'ML01':q},T,T); self.assertTrue(r['ML01'].abstained); self.assertEqual(r['ML01'].as_of,10)
