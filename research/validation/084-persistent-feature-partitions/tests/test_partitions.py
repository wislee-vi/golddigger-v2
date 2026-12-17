import unittest,tempfile,sqlite3
from pathlib import Path
from partitions import Store
from shared_features import compute
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);p=Path(self.t.name);self.db=p/'src';self.f=p/'features';c=sqlite3.connect(self.db);c.execute('create table index_bars(series,session,window,start,end,o,h,l,c,primary key(series,session,window,start))');self.rows=[(i*60,(i+1)*60,100+i,101+i,99+i,100+i) for i in range(25)];c.executemany('insert into index_bars values(?,?,?,?,?,?,?,?,?)',[('nifty','2026-12-16',1,*r) for r in self.rows]);c.commit();c.close()
 def test_persistence_and_prefix(self):
  s=Store(self.db,self.f);self.assertEqual(s.materialize('2026-12-16')['built'],1);self.assertIsNone(s.query('nifty','2026-12-16',1,59));r=s.query('nifty','2026-12-16',1,1200);self.assertEqual(r['feature']['close'],compute(self.rows[:20])[-1].close);self.assertFalse(r['execution_authority']);s.close();s=Store(self.db,self.f);self.assertEqual(s.materialize('2026-12-16')['reused'],1);s.close()
 def test_revision(self):
  s=Store(self.db,self.f);s.materialize('2026-12-16');c=sqlite3.connect(self.db);c.execute('update index_bars set c=c+0.1 where start=0');c.commit();c.close();self.assertEqual(s.materialize('2026-12-16')['built'],1);self.assertEqual(s.c.execute('select count(*) from partitions').fetchone()[0],2);s.close()
 def test_corruption(self):
  s=Store(self.db,self.f);s.materialize('2026-12-16');s.c.execute("update partitions set payload='{}'");s.c.commit();self.assertRaises(ValueError,s.materialize,'2026-12-16');s.close()
 def test_gap_reset(self):
  c=sqlite3.connect(self.db);c.execute('delete from index_bars where start=600');c.commit();c.close();s=Store(self.db,self.f);s.materialize('2026-12-16');r=s.query('nifty','2026-12-16',1,1500);self.assertIsNone(r['feature']['sma20']);s.close()
