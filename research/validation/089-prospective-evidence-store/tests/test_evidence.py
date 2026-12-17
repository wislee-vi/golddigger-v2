import unittest,tempfile,sqlite3,hashlib,json
from pathlib import Path
from evidence import Journal
class T(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Path(self.t.name)/'db';self.j=Journal(self.p);self.addCleanup(self.j.close);self.m=dict(provider='Dhan',segment='NSE_FNO',security_id='123',expiry='2027-01-26',strike=25000,side='CE',lot=65,session='2026-12-16',received_at='2026-12-16T04:00:00Z');self.raw=b'synthetic master';self.h=self.j.master(self.m,self.raw);self.q={**self.m,'master_sha256':hashlib.sha256(self.raw).hexdigest(),'packet_kind':'depth','published_at':None,'depth_received_at':'2026-12-16T04:30:00Z','connection_generation':'fixture','bid':100,'ask':101,'bid_size':65,'ask_size':65};self.d={**self.m,'at':'2026-12-16T04:30:01Z','connected_at':'2026-12-16T04:00:00Z','connection_generation':'fixture','units':65,'action':'buy'}
 def add(self,q=None):return self.j.quote('q1',self.h,q or self.q,b'synthetic depth',self.d)
 def status(self):return json.loads(self.j.c.execute("select body from entries where kind='quote'").fetchone()[0])
 def test_receipt(self):self.add();r=self.status();self.assertEqual(r['consistency'],'receipt_only_research');self.assertFalse(r['execution_authority']);self.assertEqual(r['identity_authentication'],'unverified')
 def test_identity(self):self.add({**self.q,'strike':25100});self.assertEqual(self.status()['consistency'],'identity_mismatch')
 def test_depth(self):self.add({**self.q,'ask_size':0});self.assertEqual(self.status()['consistency'],'insufficient_side_size')
 def test_idempotent(self):self.assertEqual(self.add(),self.add());self.assertEqual(self.j.audit()['events'],2);self.assertRaises(ValueError,self.add,{**self.q,'bid':99})
 def test_append_only(self):self.add();self.assertRaises(sqlite3.IntegrityError,self.j.c.execute,'delete from entries')
 def test_unknown_master(self):self.assertRaises(ValueError,self.j.quote,'x','0'*64,self.q,b'raw',self.d)
 def test_restart(self):self.add();j=Journal(self.p);self.assertEqual(j.audit(),self.j.audit());j.close()
