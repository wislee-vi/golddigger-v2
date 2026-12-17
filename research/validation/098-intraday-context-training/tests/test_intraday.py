import unittest
from intraday import POINTS,H,features,make_day,splits,fit,score,SPAN
class T(unittest.TestCase):
 def test_nonoverlap(self):self.assertTrue(all(b-a>H for a,b in zip(POINTS,POINTS[1:])))
 def test_causal(self):
  a=[(i*60,100+i*.01,101+i*.01,99+i*.01,100+i*.01) for i in range(375)];x=features(a,60);a[80]=(4800,1,1,1,1);self.assertEqual(features(a,60),x);self.assertEqual(len(x),20)
 def test_session_groups(self):
  g=[[{'day':i,'i':j} for j in POINTS] for i in range(SPAN)];a,b,c=next(splits(g));self.assertLess(max(s['day'] for s in a),min(s['day'] for s in b));self.assertLess(max(s['day'] for s in b),min(s['day'] for s in c));self.assertEqual(len(c),200)
 def test_overlap(self):self.assertRaises(ValueError,fit,'ML01',[{'matured':1}],[{'t':1}],False)
 def test_minority_metrics(self):
  x={'accepted':False,'eligible':True,'y':1,'pclass':0,'baseclass':0,'loss':1.,'prior_loss':1.};r=score('ML03',[x]);self.assertEqual(r['class_metrics']['1']['recall'],0);self.assertIsNone(r['class_metrics']['1']['precision'])
