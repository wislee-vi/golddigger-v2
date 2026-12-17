import unittest,numpy as np
from models import extract,cusum,kernel,Platt,Model,Row,MAX_TRAIN,validate_rows
from train import sample,typed
from ml_shadow import REGISTRY
from replay import stats
class T(unittest.TestCase):
 def test_prices(self):
  for p in ([[1,2,3,4,5]],[[1,2,3,4,5,0]],[[1,2,3,4,5,float('nan')]],[[True]*6]):self.assertRaises(ValueError,extract,p,'ML01')
  self.assertTrue(np.array_equal(extract([[100]*6],'ML01'),np.zeros((1,5))))
 def test_native_features(self):
  prices=[100.,100.1,99.9,100.2,100.3,100.4];s={'t':600,'prices':prices,'returns':list(np.diff(prices)/np.array(prices[:-1])),'matured':620,'labels':{'ML01':'up'}};x,_=typed('ML01',s);self.assertTrue(np.allclose(extract([prices],'ML01')[0],REGISTRY['ML01'].api.features(x),atol=1e-12))
 def test_fidelity(self):
  a=np.array([[.1,.2,.3,.4,.5],[-.3,.5,.1,.2,-.1]]);k=kernel(a,a,'ML02',True);self.assertTrue(np.allclose(k,k.T));self.assertTrue(np.allclose(np.diag(k),1));self.assertGreaterEqual(np.linalg.eigvalsh(k).min(),-1e-10);self.assertRaises(ValueError,kernel,np.zeros((129,5)),a,'ML02',True)
 def test_cusum(self):
  z=np.array([[-1,-1,1,1,1],[1,1,1,1,1]]);self.assertTrue(np.allclose(cusum(z),[.75,0]));self.assertTrue(np.allclose(np.diag(kernel(z,z,'ML04',True)),1+cusum(z)**2))
 def test_calibration(self):
  s=np.tile([-2.,2.],40);y=np.tile([0,1],40);m=Platt().fit(s,y);self.assertTrue(m.valid);self.assertGreater(m.predict([2])[0],.65);self.assertFalse(Platt().fit(s,np.tile([0,0,1,1],20)).valid);self.assertFalse(Platt().fit(s,np.ones(80)).valid)
 def test_labels(self):
  self.assertRaises(ValueError,validate_rows,[Row('a',100,120,(100.,)*6,.9)],'ML03');self.assertRaises(ValueError,validate_rows,[Row('a',100,120,(100.,)*6,True)],'ML03')
 def test_overlap(self):
  a=[Row('a',100,120,(100.,)*6,0)];b=[Row('b',130,150,(100.,)*6,1)];self.assertRaises(ValueError,Model('ML03',True).fit,a,b,200)
 def test_abstention(self):
  m=Model('ML03',True);p,q=m.predict([Row('a',100,120,(100.,)*6,0)]);self.assertEqual(p[0],-1);self.assertTrue(np.isnan(q).all())
 def test_baseline(self):
  x=[{'y':1,'pred':1,'majority':0,'p':[.2,.8],'prior':[.8,.2]}];r=stats('ML03',x);self.assertEqual(r['accuracy'],1);self.assertEqual(r['training_majority_accuracy_same_rows'],0)
