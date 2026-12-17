import unittest
from train import sample,typed,fit
class T(unittest.TestCase):
 def test_labels_and_clock(self):
  p={i:100+i*.01 for i in range(81)};s=sample('2026-11-05',p);self.assertEqual(s['labels']['ML01'],'up');self.assertEqual(s['matured']-s['t'],20)
  for k in ('ML01','ML02','ML03','ML04'):
   x,y=typed(k,s);self.assertEqual(x.as_of,s['t']);self.assertGreater(y.matured,x.as_of);self.assertEqual(x.history[-1][0],x.as_of)
 def test_no_future_input(self):
  p={i:100+i*.01 for i in range(81)};a=sample('2026-11-05',p);p[80]=90;b=sample('2026-11-05',p);self.assertEqual(typed('ML01',a)[0],typed('ML01',b)[0]);self.assertNotEqual(a['labels'],b['labels'])
 def test_gap(self):self.assertRaises(ValueError,sample,'2026-11-05',{60:100})
 def test_split_overlap(self):
  a=sample('2026-11-05',{i:100+i*.01 for i in range(81)});self.assertRaises(ValueError,fit,'ML01',[a],[a],a['t'])
