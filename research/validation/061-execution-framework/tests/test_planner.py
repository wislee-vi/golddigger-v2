import unittest
from planner import ready
def task(i,s='queued',d=(),p=0):return dict(id=i,state=s,deps=d,priority=p)
class Tests(unittest.TestCase):
 def test_priority(self):self.assertEqual(ready([task('a',p=1),task('b')],1),['b'])
 def test_dependency(self):self.assertEqual(ready([task('a','accepted'),task('b',d=['a'])]),['b'])
 def test_failure(self):self.assertEqual(ready([task('a','failed'),task('b',d=['a'])]),[])
 def test_capacity(self):self.assertEqual(ready([task('a','running'),task('b')],1),[])
 def test_unknown(self):self.assertEqual(ready([task('a',d=['x'])]),[])
 def test_duplicate(self):
  with self.assertRaises(ValueError):ready([task('a'),task('a')])
