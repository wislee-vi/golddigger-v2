import unittest
from neural_fabric import Journal
from integrated import IntegratedShadow
T='2026-01-01T00:00:00+00:00'
class Tests(unittest.TestCase):
 def setUp(self): self.j=Journal(':memory:',24); self.s=IntegratedShadow(self.j)
 def tearDown(self): self.j.close()
 def test_native(self):
  r=self.s.evaluate('c',{},T,T,'synthetic'); self.assertEqual(len(r),12); self.assertTrue(all(x.abstained for x in r.values())); self.assertEqual(len(list(self.j.replay(T))),12)
 def test_retry(self):
  for _ in range(2): self.s.evaluate('c',{},T,T,'synthetic')
  self.assertEqual(len(list(self.j.replay(T))),12)
 def test_mode(self):
  with self.assertRaises(ValueError): self.s.evaluate('c',{},T,T,'unknown')
  self.assertEqual(list(self.j.replay(T)),[])
 def test_capacity(self):
  self.j.max_events=11
  with self.assertRaises(OverflowError): self.s.evaluate('c',{},T,T,'synthetic')
  self.assertEqual(list(self.j.replay(T)),[])
