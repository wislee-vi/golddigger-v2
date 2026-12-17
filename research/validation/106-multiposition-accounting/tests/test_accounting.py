import unittest,tempfile,sqlite3
from pathlib import Path
from accounting import Book,Fill
class T(unittest.TestCase):
 def setUp(self):self.d=tempfile.TemporaryDirectory();self.p=Path(self.d.name)/'book.db';self.b=Book(self.p,'synthetic-a',1000000)
 def tearDown(self):self.b.close();self.d.cleanup()
 def f(self,e,c='CE',s='BUY',q=10,p=1000,fee=100,t=1):return Fill(e,c,s,q,5,p,fee,t)
 def test_multiple_partial(self):
  self.b.append(self.f('a'));self.b.append(self.f('b','PE',q=20,t=2));self.b.append(self.f('c',s='SELL',q=5,p=1500,t=3));r=self.b.reconcile();self.assertEqual(r['positions']['CE']['qty'],5);self.assertEqual(r['positions']['PE']['qty'],20);self.assertEqual(r['realized_gross_paise'],'2500');self.assertEqual(r['cash_paise'],977200)
 def test_closed(self):
  self.b.append(self.f('a'));r=self.b.append(self.f('b',s='SELL',p=1500,t=2));self.assertEqual(r['cash_paise'],1004800);self.assertFalse(r['positions'])
 def test_duplicate_restart(self):
  f=self.f('a');a=self.b.append(f);self.b.close();self.b=Book(self.p,'synthetic-a',1000000);self.assertEqual(a,self.b.append(f));self.assertRaises(ValueError,self.b.append,self.f('a',p=2000));self.assertEqual(a,self.b.reconcile())
 def test_oversell(self):
  self.assertRaises(ValueError,self.b.append,self.f('a',s='SELL'));self.assertEqual(self.b.reconcile()['events'],0)
 def test_cash(self):self.assertRaises(ValueError,self.b.append,self.f('a',q=1000,p=10000));self.assertEqual(self.b.reconcile()['events'],0)
 def test_isolation(self):
  self.b.append(self.f('a'));b=Book(self.p,'synthetic-b',1000000);self.assertEqual(b.reconcile()['events'],0);b.close()
 def test_out_of_order(self):
  self.b.append(self.f('a',t=2));self.assertRaises(ValueError,self.b.append,self.f('b',t=1))
 def test_whole_lot(self):self.assertRaises(ValueError,self.b.append,self.f('a',q=7))
 def test_append_only(self):
  self.b.append(self.f('a'));self.assertRaises(sqlite3.IntegrityError,self.b.c.execute,'delete from fills');self.b.c.rollback()
 def test_average_basis(self):
  self.b.append(self.f('a',q=5,p=100));self.b.append(self.f('b',q=10,p=200,t=2));r=self.b.append(self.f('c',s='SELL',q=5,p=300,t=3));self.assertEqual(r['realized_gross_paise'],'2000/3')
