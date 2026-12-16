import unittest
from dataclasses import replace
from neural_fabric import Journal,Event
from ml_shadow import REGISTRY
from cycles import commit_cycle
T='2026-01-01T00:00:00+00:00'
class Tests(unittest.TestCase):
 def setUp(self):
  self.j=Journal(':memory:',24); self.e=[Event('c:'+k,'intelligence','ml_shadow',T,T,v.sha256,'synthetic',{'model_id':k,'shadow_only':True,'decision_authority':False}) for k,v in REGISTRY.items()]
 def tearDown(self): self.j.close()
 def test_atomic(self): self.assertTrue(commit_cycle(self.j,'c',self.e)); self.assertEqual(len(list(self.j.replay(T))),12); self.assertFalse(commit_cycle(self.j,'c',self.e))
 def test_missing(self):
  with self.assertRaises(ValueError): commit_cycle(self.j,'c',self.e[:-1])
  self.assertEqual(list(self.j.replay(T)),[])
 def test_conflict(self):
  self.j.append(self.e[0]);
  with self.assertRaises(ValueError): commit_cycle(self.j,'c',self.e)
  self.assertEqual(len(list(self.j.replay(T))),1)
 def test_capacity(self):
  self.j.max_events=11
  with self.assertRaises(OverflowError): commit_cycle(self.j,'c',self.e)
  self.assertEqual(list(self.j.replay(T)),[])
 def test_authority(self):
  e=self.e.copy(); e[-1]=replace(e[-1],payload={**e[-1].payload,'decision_authority':True})
  with self.assertRaises(ValueError): commit_cycle(self.j,'c',e)
  self.assertEqual(list(self.j.replay(T)),[])
