import unittest,tempfile,sqlite3
from pathlib import Path
from forward import Store,protocol
P={'frozen_at':'2026-12-16T16:00:00Z','first_session':'2026-12-17','build_sha256':'a'*64,'requirements':{'sessions':30,'trades':50,'flag_sessions':30},'authority':False}
def row(**kw):
 return dict({'session':'2026-12-17','received_at':'2026-12-17T05:00:00Z','source':'provider_transport','source_sha256':'b'*64,'build_sha256':'a'*64,'status':'receipt_only_research'},**kw)
class T(unittest.TestCase):
 def setUp(self):self.d=tempfile.TemporaryDirectory();self.path=Path(self.d.name)/'j.db';self.s=Store(self.path,P)
 def tearDown(self):self.s.close();self.d.cleanup()
 def test_unreviewed(self):
  a=self.s.append(row());self.assertEqual(a['unreviewed_receipt_sessions'],1);self.assertEqual(a['accepted_forward_sessions'],0);self.assertEqual(a['accepted_forward_trades'],0)
 def test_duplicate(self):self.assertEqual(self.s.append(row()),self.s.append(row()))
 def test_synthetic(self):self.assertEqual(self.s.append(row(source='fixture'))['classifications'],{'synthetic_excluded':1})
 def test_pre_freeze(self):self.assertEqual(self.s.append(row(session='2026-12-16',received_at='2026-12-16T05:00:00Z'))['classifications'],{'pre_freeze_excluded':1})
 def test_offhours(self):self.assertEqual(self.s.append(row(received_at='2026-12-17T16:00:00Z'))['classifications'],{'outside_regular_session':1})
 def test_bad_depth(self):self.assertEqual(self.s.append(row(status='quarantined_invalid_depth'))['classifications'],{'invalid_or_missing_depth':1})
 def test_build(self):self.assertEqual(self.s.append(row(build_sha256='c'*64))['classifications'],{'build_mismatch':1})
 def test_restart(self):
  a=self.s.append(row());self.s.close();self.s=Store(self.path,P);self.assertEqual(a,self.s.audit())
 def test_protocol(self):self.assertRaises(ValueError,Store,self.path,dict(P,build_sha256='c'*64))
 def test_immutability(self):
  self.s.append(row());self.assertRaises(sqlite3.IntegrityError,self.s.c.execute,'delete from observations');self.s.c.rollback()
 def test_invalid_clock(self):self.assertRaises(ValueError,self.s.append,row(received_at='2026-12-18T05:00:00Z'))
 def test_no_threshold_bypass(self):self.assertRaises(ValueError,protocol,dict(P,requirements={'sessions':1,'trades':1,'flag_sessions':1}))
