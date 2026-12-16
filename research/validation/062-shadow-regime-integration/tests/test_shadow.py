import unittest
from neural_fabric import Journal
from shadow import ShadowPipeline
T='2026-01-01T00:00:00+00:00'
class Tests(unittest.TestCase):
 def setUp(self):self.j=Journal(':memory:',24);self.p=ShadowPipeline(self.j)
 def tearDown(self):self.j.close()
 def test_cycle(self):
  r=self.p.evaluate('a',[100]*61,{},T,T,'synthetic');self.assertEqual(r['native_count'],12);self.assertEqual(r['abstentions'],12);self.assertFalse(r['decision_authority']);self.assertEqual(r['routing']['regimes'],('uncertain',));self.assertEqual(len(list(self.j.replay(T))),12)
 def test_retry(self):
  for _ in range(2):self.p.evaluate('a',[100]*61,{},T,T,'synthetic')
  self.assertEqual(len(list(self.j.replay(T))),12)
 def test_invalid_mode(self):
  with self.assertRaises(ValueError):self.p.evaluate('a',[100]*61,{},T,T,'invalid')
  self.assertEqual(list(self.j.replay(T)),[])
