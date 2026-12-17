import unittest
from expanded import folds,SPAN,TRAIN,CAL,EVAL,END
class T(unittest.TestCase):
 def test_split(self):
  a,b,c=next(folds(list(range(SPAN))));self.assertEqual((len(a),len(b),len(c)),(TRAIN,CAL,EVAL));self.assertEqual(min(b)-max(a),2);self.assertEqual(min(c)-max(b),2)
 def test_disjoint(self):
  x=list(folds(list(range(SPAN*3))));self.assertEqual(len(x),3);self.assertLess(max(x[0][2]),min(x[1][0]))
 def test_short(self):self.assertEqual(list(folds(list(range(SPAN-1)))),[])
 def test_cutoff(self):self.assertLess(END,'2026-11-25')
