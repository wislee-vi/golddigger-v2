import unittest,numpy as np
from probability import fit,joint,projections
class T(unittest.TestCase):
 def test_prior(self):
  x=np.zeros((20,2));y=np.array([0]*15+[1]*5);m=fit(x,y,x,y,2);self.assertIsNone(m.lam);self.assertTrue(np.array_equal(m.predict(x)[0],m.prior))
 def test_planted(self):
  x=np.tile([[-1.,0.],[1.,0.]],(50,1));y=np.tile([0,1],50);m=fit(x,y,x,y,2);self.assertIsNotNone(m.lam);self.assertGreater(m.predict([[1,0]])[0,1],.65);self.assertEqual(m,fit(x,y,x,y,2))
 def test_no_signal(self):
  x=np.tile([[-1.],[1.]],(50,1));y=np.tile([0,0,1,1],25);self.assertIsNone(fit(x,y,x,y,2).lam)
 def test_joint(self):
  p=joint([.5,.7],[.2,.8]);self.assertTrue(np.allclose(p.sum(axis=1),1));q=projections(p,[True,False]);self.assertTrue(np.allclose(q['ML02'][:,1]+q['ML03'][:,1], [.5,.7]));self.assertEqual(q['ML04'][1,1],0);self.assertEqual(q['ML04'][0,1],q['ML02'][0,1])
 def test_invalid(self):
  self.assertRaises(ValueError,joint,[1.2],[.5]);self.assertRaises(ValueError,fit,[[float('nan')]],np.array([0]),[[1]],np.array([0]),2)
