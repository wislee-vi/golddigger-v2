import unittest
from datetime import datetime
from features import features,IST
T=int(datetime(2026,10,1,9,15,tzinfo=IST).timestamp())
def rows(n):return [(T+i*60,100+i,102+i,99+i,101+i) for i in range(n)]
class Tests(unittest.TestCase):
 def test_eight_frames(self):self.assertEqual(len(features(rows(375),T+375*60)['bars']),8)
 def test_no_future(self):self.assertEqual(features(rows(375),T+180),features(rows(3),T+180))
 def test_completed_only(self):
  r=features(rows(10),T+4*60)['bars'];self.assertEqual(r['3']['end'],T+180);self.assertIsNone(r['5'])
 def test_gap(self):self.assertIsNone(features(rows(3)[::2],T+180)['bars']['3'])
 def test_daily(self):
  self.assertIsNone(features(rows(375),T+374*60)['bars']['daily']);self.assertEqual(features(rows(375),T+375*60)['bars']['daily']['close'],475)
 def test_ohlc(self):
  r=features(rows(3),T+180)['bars']['3'];self.assertEqual((r['open'],r['high'],r['low'],r['close']),(100,104,99,103))
 def test_duplicate(self):
  with self.assertRaises(ValueError):features(rows(1)*2,T+60)
 def test_authority(self):self.assertFalse(features(rows(1),T+60)['decision_authority'])
