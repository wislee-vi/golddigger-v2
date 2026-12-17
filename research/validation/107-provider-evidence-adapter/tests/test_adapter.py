import unittest,tempfile,json
from pathlib import Path
from adapter import master_rows,decode_quote,ingest
from evidence import Journal
H='EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,UNDERLYING_SYMBOL,LOT_SIZE,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE\n'
ROW='NSE,D,123,OPTIDX,NIFTY,65.0,2027-01-26,25000.0,CE\n'
T='2026-12-16T05:00:00Z';Q='2026-12-16T05:00:01Z'
def raw(sid='123',bid=100,ask=101):
 return json.dumps({'status':'success','data':{'NSE_FNO':{sid:{'depth':{'buy':[{'price':bid,'quantity':65}],'sell':[{'price':ask,'quantity':65}]}}}}}).encode()
class Tests(unittest.TestCase):
 def test_master(self):self.assertEqual(master_rows((H+ROW).encode(),T)['123']['lot'],65)
 def test_duplicate(self):self.assertFalse(master_rows((H+ROW+ROW).encode(),T))
 def test_economic_duplicate(self):self.assertFalse(master_rows((H+ROW+ROW.replace('123','124')).encode(),T))
 def test_expired(self):self.assertFalse(master_rows((H+ROW.replace('2027-01-26','2026-12-15')).encode(),T))
 def test_schema(self):self.assertRaises(ValueError,master_rows,b'x,y\n1,2',T)
 def test_wrong_identity(self):self.assertRaises(ValueError,decode_quote,raw('999'),'123')
 def test_crossed(self):self.assertRaises(ValueError,decode_quote,raw(bid=102),'123')
 def test_duplicate_json(self):self.assertRaises(ValueError,decode_quote,b'{"status":"success","status":"success"}','123')
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   j=Journal(Path(d)/'j.db');a=ingest(j,(H+ROW).encode(),T,raw(),Q,'123',T,'fixture');self.assertEqual(a['status'],'receipt_only_research');self.assertFalse(a['execution_authority']);self.assertEqual(j.audit()['events'],4)
   self.assertEqual(a,ingest(j,(H+ROW).encode(),T,raw(),Q,'123',T,'fixture'));j.close();j=Journal(Path(d)/'j.db');self.assertEqual(j.audit()['events'],4);j.close()
 def test_offhours(self):
  with tempfile.TemporaryDirectory() as d:
   j=Journal(Path(d)/'j.db');a=ingest(j,(H+ROW).encode(),T,raw(),'2026-12-16T16:00:00Z','123',T,'fixture');self.assertEqual(a['status'],'outside_regular_session');j.close()
 def test_quarantine(self):
  with tempfile.TemporaryDirectory() as d:
   j=Journal(Path(d)/'j.db');a=ingest(j,(H+ROW).encode(),T,raw('999'),Q,'123',T,'fixture');self.assertEqual(a['status'],'quarantined_invalid_depth');self.assertEqual(j.audit()['events'],4);j.close()
 def test_clock(self):
  with tempfile.TemporaryDirectory() as d:
   j=Journal(Path(d)/'j.db');self.assertRaises(ValueError,ingest,j,(H+ROW).encode(),Q,raw(),T,'123',T,'fixture');j.close()
