import unittest,tempfile,sqlite3,fcntl
from pathlib import Path
from jobs import Jobs,run
class T(unittest.TestCase):
 def setUp(self):self.d=tempfile.TemporaryDirectory();self.p=Path(self.d.name)/'j.db';self.j=Jobs(self.p);self.j.submit('test','recovery-canary')
 def tearDown(self):self.j.close();self.d.cleanup()
 def test_duplicate(self):self.assertEqual(self.j.submit('test','recovery-canary')['completed_steps'],0);self.assertRaises(ValueError,self.j.submit,'test','verify-research-evidence')
 def test_allowlist(self):self.assertRaises(ValueError,self.j.submit,'new','shell');self.assertRaises(ValueError,self.j.submit,'../x','recovery-canary')
 def test_restart(self):
  a=run(self.p,'test',stop_after=1);self.assertEqual(a['completed_steps'],1);self.j.close();self.j=Jobs(self.p);b=run(self.p,'test');self.assertEqual(b['status'],'completed');self.assertEqual(a['steps'][0],b['steps'][0]);self.assertEqual(b,run(self.p,'test'))
 def test_checkpoint_conflict(self):self.j.checkpoint('test',0,{'x':1});self.assertRaises(ValueError,self.j.checkpoint,'test',0,{'x':2})
 def test_order(self):self.assertRaises(ValueError,self.j.checkpoint,'test',2,{})
 def test_immutable(self):
  self.j.checkpoint('test',0,{});self.assertRaises(sqlite3.IntegrityError,self.j.c.execute,'delete from steps');self.j.c.rollback()
 def test_lock(self):
  with self.p.with_suffix('.lock').open('a') as f:
   fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);self.assertEqual(run(self.p,'test')['status'],'worker_busy')
 def test_unknown(self):self.assertRaises(ValueError,self.j.status,'missing')
