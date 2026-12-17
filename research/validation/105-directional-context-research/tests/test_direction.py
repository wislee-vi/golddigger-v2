import unittest,numpy as np
from direction import context,mapping,score,moving
class T(unittest.TestCase):
 def bars(self):return [(j,100+j*.01,100+j*.01+.01,100+j*.01-.01,100+j*.01) for j in range(100)]
 def test_no_future(self):
  a=self.bars();b=a[:61]+[(j,999,1000,998,999) for j in range(61,100)];self.assertEqual(context(a,60),context(b,60));self.assertEqual(context(a,60,v=a),context(b,60,v=b))
 def test_minimum(self):self.assertRaises(ValueError,context,self.bars(),59)
 def test_flat(self):
  a=[(j,100,100,100,100) for j in range(61)];self.assertTrue(np.isfinite(context(a,60)).all())
 def test_mapping(self):
  z=mapping(np.array([[1.,2.],[-1.,-2.]]),np.zeros(2),np.ones(2));self.assertTrue(np.allclose(z[0,:2],-z[1,:2]));self.assertTrue(np.allclose(z[0,2:],z[1,2:]));self.assertTrue(np.all(np.abs(z)<=1))
 def test_moving(self):self.assertEqual(len(moving([{'labels':{'ML01':x}} for x in ('up','range','down')])),2)
 def test_score(self):self.assertLess(score(.8,1),score(.2,1));self.assertLess(score(.2,0),score(.8,0))
