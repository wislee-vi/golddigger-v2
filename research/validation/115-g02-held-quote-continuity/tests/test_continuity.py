import unittest,tempfile,json
from pathlib import Path
from continuity import Collector,coverage,ID
H=b'EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,UNDERLYING_SYMBOL,LOT_SIZE,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE\nNSE,D,123,OPTIDX,NIFTY,65,2027-01-26,25000,CE\n'
T='2026-12-17T05:00:00Z'
def ts(n):return '2026-12-17T05:00:%02dZ'%n
def packet(sid='123',bid=100,ask=101,qty=65):
 return json.dumps({'status':'success','data':{'NSE_FNO':{sid:{'depth':{'buy':[{'price':bid,'quantity':qty}],'sell':[{'price':ask,'quantity':qty}]}}}}}).encode()
class Tests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'q.db';self.c=Collector(self.p,H,T,'123','fixture','g1',T)
 def tearDown(self):self.c.close();self.tmp.cleanup()
 def put(self,n,raw=None,**kw):return self.c.record(packet() if raw is None else raw,ts(n),ts(n),65,**kw)
 def cov(self,n):return coverage(self.c.j,{k:self.c.m[k] for k in ID},T,ts(n),65,'fixture')
 def test_complete(self):
  for n in (0,2,4):self.put(n)
  a=self.cov(4);self.assertTrue(a['receipt_path_complete']);self.assertFalse(a['execution_authority'])
 def test_gap(self):self.put(0);self.put(5);self.assertIn('receipt_gap',self.cov(5)['gaps'])
 def test_trailing(self):self.put(0);self.assertIn('trailing_gap',self.cov(5)['gaps'])
 def test_empty(self):self.assertIn('no_quotes',self.cov(0)['gaps'])
 def test_identity(self):self.assertEqual(self.put(0,packet('999'))['status'],'quarantined_invalid_depth')
 def test_cross(self):self.assertEqual(self.put(0,packet(bid=102))['status'],'quarantined_invalid_depth')
 def test_size(self):self.assertEqual(self.put(0,packet(qty=1))['status'],'insufficient_side_size')
 def test_latency(self):self.assertEqual(self.c.record(packet(),T,ts(4),65)['status'],'request_latency_exceeded')
 def test_failure(self):self.c.record(None,T,T,65,failure='transport_failure');self.assertFalse(self.cov(0)['receipt_path_complete'])
 def test_duplicate(self):self.put(0);self.put(0);self.assertEqual(self.cov(0)['observations'],1)
 def test_reconnect(self):
  self.put(0);self.c.close();self.c=Collector(self.p,H,T,'123','fixture','g2',T);self.put(2);self.assertIn('connection_changed',self.cov(2)['gaps'])
 def test_source(self):
  self.put(0);a=coverage(self.c.j,{k:self.c.m[k] for k in ID},T,T,65,'provider_transport');self.assertEqual(a['observations'],0)
 def test_units(self):self.assertRaises(ValueError,self.c.record,packet(),T,T,1)
 def test_clock(self):self.assertRaises(ValueError,self.c.record,packet(),ts(2),T,65)
