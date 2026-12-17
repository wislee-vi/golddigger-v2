import unittest,sqlite3,tempfile,datetime,fcntl
from pathlib import Path
from handoff import snapshot,handoff
from partitions import Store
class Test(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Path(self.t.name);self.d=self.p/'db';self.f=self.p/'features';self.day='2026-12-16';self.start=int(datetime.datetime.fromisoformat(self.day+'T09:15:00+05:30').timestamp());c=sqlite3.connect(self.d);c.execute('create table index_bars(series,session,window,start,end,o,h,l,c,primary key(series,session,window,start))');c.executemany('insert into index_bars values(?,?,?,?,?,?,?,?,?)',[('nifty',self.day,1,self.start+i*60,self.start+(i+1)*60,100+i,101+i,99+i,100+i) for i in range(25)]);c.commit();c.close();s=Store(self.d,self.f);s.materialize(self.day);s.close()
 def test_prefix(self):
  q=snapshot(self.d,self.f,self.day,self.start+1200);self.assertEqual(q['frames']['nifty:1']['feature']['close'],119);self.assertEqual(len(q['missing']),15);self.assertFalse(q['execution_authority'])
 def test_no_future(self):self.assertEqual(snapshot(self.d,self.f,self.day,self.start+59)['frames'],{})
 def test_changed_source(self):
  with sqlite3.connect(self.d) as c:c.execute('update index_bars set c=c+0.1')
  self.assertRaises(ValueError,snapshot,self.d,self.f,self.day,self.start+1200)
 def test_corruption(self):
  with sqlite3.connect(self.f) as c:c.execute("update partitions set payload='{}'")
  self.assertRaises(ValueError,snapshot,self.d,self.f,self.day,self.start+1200)
 def test_resource_lock(self):
  with (self.p/'backfill.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);self.assertRaises(BlockingIOError,handoff,self.d,self.f,self.p,self.p/'result',lambda *a,**k:self.fail('must not run'))
 def test_wrong_session(self):self.assertRaises(ValueError,snapshot,self.d,self.f,'2026-12-15',self.start)
