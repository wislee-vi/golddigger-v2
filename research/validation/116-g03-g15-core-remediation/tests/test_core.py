import unittest,tempfile
from core import charges,pool,performance,flags,backup_drill,verify_pins
S={'from':'2026-01-01','through':'2026-12-31','scope':'fixture','flat_paise':100,'exchange':'1/1000','regulatory':'0','gst':'18/100','stt_sell':'1/100','stamp_buy':'1/1000'}
L={'per_trade':2000,'daily':3000,'weekly':5000,'max_positions':1}
Q={'contract':'a','qty':5,'lot':5,'premium_paise':100,'entry_fee':10,'exit_fee':10}
B={'cash_paise':10000,'positions':{}}
class T(unittest.TestCase):
 def test_pins(self):self.assertGreater(verify_pins(),10)
 def test_fee(self):self.assertEqual(charges([S],'2026-12-16','BUY',5,1000),129);self.assertEqual(charges([S],'2026-12-16','SELL',5,1000),174)
 def test_date(self):self.assertRaises(ValueError,charges,[S],'2027-01-01','BUY',5,1000)
 def test_overlap(self):self.assertRaises(ValueError,charges,[S,S],'2026-12-16','BUY',5,1000)
 def test_pool(self):self.assertTrue(pool(B,[Q],L,0,0)['fixture_checks_pass'])
 def test_duplicate(self):self.assertIn('duplicate_or_average',pool(B,[Q,Q],L,0,0)['reasons'])
 def test_loss(self):self.assertIn('daily_pool',pool(B,[Q],L,-2800,0)['reasons'])
 def test_cash(self):self.assertIn('cash',pool(dict(B,cash_paise=1),[Q],L,0,0)['reasons'])
 def test_lot(self):self.assertIn('whole_lot',pool(B,[dict(Q,qty=1)],L,0,0)['reasons'])
 def test_max(self):self.assertIn('position_count',pool(B,[Q,dict(Q,contract='b')],L,0,0)['reasons'])
 def test_expectancy(self):
  rows=[{'trade':'a','session':'2026-12-17','gross_paise':100,'fees_paise':10},{'trade':'b','session':'2026-12-18','gross_paise':-50,'fees_paise':10}]
  a=performance(rows,'fixture');self.assertEqual(a['net_paise'],30);self.assertEqual(a['net_without_largest_winner_paise'],-60);self.assertEqual(a,performance(rows,'fixture'))
 def test_empty(self):self.assertIsNone(performance([],'fixture')['mean_net_paise'])
 def test_nonfixture(self):self.assertRaises(ValueError,performance,[],'actual')
 def test_flags(self):
  a=flags([{'id':'1','session':'2026-12-17','flag':True,'outcome':True,'scope':'fixture'},{'id':'2','session':'2026-12-17','flag':False,'outcome':False,'scope':'fixture'}]);self.assertEqual(a['lift'],2);self.assertEqual(a['accepted_flag_sessions'],0)
 def test_restore(self):
  with tempfile.TemporaryDirectory() as d:self.assertTrue(backup_drill(d)['restored_exactly'])
