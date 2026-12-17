import unittest,math,statistics
from shared_features import compute,SharedFeatures
from cache import start
class Features(unittest.TestCase):
 def rows(self,n=40):return [(i*60,(i+1)*60,100+i,101+i,99+i,100+i) for i in range(n)]
 def test_prefix(self):
  rows=self.rows();all=compute(rows)
  for i in range(len(rows)):self.assertEqual(compute(rows[:i+1])[-1],all[i])
 def test_warmup(self):
  a=compute(self.rows());self.assertIsNone(a[18].sma20);self.assertEqual(a[19].sma20,109.5);self.assertIsNone(a[13].rsi14);self.assertEqual(a[14].rsi14,100);self.assertEqual(a[13].atr14,2);self.assertIsNone(a[19].realized_vol20);self.assertAlmostEqual(a[20].realized_vol20,statistics.stdev(math.log((101+i)/(100+i)) for i in range(20)))
 def test_flat(self):
  a=compute([(i*60,(i+1)*60,100,100,100,100) for i in range(21)]);self.assertEqual(a[-1].rsi14,50);self.assertEqual(a[-1].atr14,0);self.assertEqual(a[-1].realized_vol20,0)
 def test_falling(self):
  a=compute([(i*60,(i+1)*60,100-i,101-i,99-i,100-i) for i in range(21)]);self.assertEqual(a[-1].rsi14,0);self.assertLess(a[-1].macd,0)
 def test_real_cache(self):
  c=SharedFeatures();r=c.refresh();d=c.cache.snapshot.sessions[-1];t=start(d);self.assertEqual(r['feature_groups_added'],len(c.cache.snapshot.groups));self.assertIsNone(c.query('nifty',d,5,t+299));self.assertEqual(c.query('nifty',d,5,t+300).end,t+300);ctx=c.context('nifty',d,t+3600);self.assertFalse(ctx['decision_authority']);self.assertEqual(len(ctx['frames']),8);self.assertIsNone(ctx['frames']['375']);self.assertEqual(c.refresh()['feature_groups_added'],0)
