import tempfile,unittest,sqlite3
from pathlib import Path
from ledger import Ledger
class T(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Path(self.t.name)/'db';self.l=Ledger(self.p);self.addCleanup(self.l.close)
 def test_accounting(self):
  r=self.l.execute_fixture('synthetic-a');self.assertEqual((r['gross'],r['fees'],r['net'],r['closing_equity']),('19500','100','19400','119400'));self.assertFalse(r['authority'])
 def test_repeat(self):self.assertEqual(self.l.execute_fixture('synthetic-a'),self.l.execute_fixture('synthetic-a'))
 def test_separate_books(self):self.l.execute_fixture('synthetic-a');self.assertEqual(self.l.reconcile('synthetic-b')['trades'],0);self.l.execute_fixture('synthetic-b');self.assertEqual(self.l.reconcile('synthetic-a')['trades'],1)
 def test_restart(self):
  a=self.l.execute_fixture('synthetic-a');r=Ledger(self.p);self.assertEqual(r.reconcile('synthetic-a'),a);r.close()
 def test_no_authority(self):self.assertRaises(ValueError,self.l.execute_fixture,'live')
 def test_immutable(self):self.l.execute_fixture('synthetic-a');self.assertRaises(sqlite3.IntegrityError,self.l.c.execute,'delete from trades')
