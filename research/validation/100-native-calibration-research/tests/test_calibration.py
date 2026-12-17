import unittest,random
from calibration import fit_calibrator,predict
from challenger import cross
class T(unittest.TestCase):
 def test_planted_signal(self):
  x=[(-2.,2.) if i%2 else (2.,-2.) for i in range(80)];y=[i%2 for i in range(80)];p=fit_calibrator(x,y,2);self.assertLess(sum(cross(predict(v,p),z) for v,z in zip(x,y))/80,.3)
 def test_shuffled_negative_control(self):
  x=[(-2.,2.) if i%2 else (2.,-2.) for i in range(80)];y=[(i//2)%2 for i in range(80)];p=fit_calibrator(x,y,2);self.assertAlmostEqual(p[0],0);self.assertAlmostEqual(predict(x[0],p)[0],.5)
 def test_prior(self):
  p=fit_calibrator([(0.,0.)]*80,[0]*60+[1]*20,2);q=predict((0.,0.),p);self.assertAlmostEqual(sum(q),1);self.assertGreater(q[0],.7)
 def test_missing(self):self.assertRaises(ValueError,fit_calibrator,[(0.,0.)]*8,[0]*8,2)
 def test_determinism(self):
  x=[(0.,1.),(1.,0.)]*10;y=[1,0]*10;self.assertEqual(fit_calibrator(x,y,2),fit_calibrator(x,y,2))
