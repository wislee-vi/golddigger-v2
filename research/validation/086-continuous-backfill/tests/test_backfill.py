import unittest
from backfill import drive
class Test(unittest.TestCase):
 def result(self,n):return dict(status='research_checks_passed',sessions_remaining=n,sessions_completed=100-n,release_certified=False)
 def test_complete(self):
  rows=iter([5,2,0]);log=[];r=drive(lambda b:self.result(next(rows)),log.append);self.assertEqual(r['status'],'complete');self.assertEqual(r['batches'],3)
 def test_stall(self):
  log=[];self.assertRaises(RuntimeError,drive,lambda b:self.result(5),log.append);self.assertEqual(log[-1]['status'],'failed')
 def test_limit(self):
  r=drive(lambda b:self.result(5),lambda s:None,max_batches=1);self.assertEqual(r['status'],'paused_batch_limit')
 def test_guard(self):
  def fail():raise RuntimeError('disk')
  log=[];self.assertRaises(RuntimeError,drive,lambda b:self.fail('unexpected work'),log.append,fail);self.assertEqual(log[-1]['status'],'failed')
 def test_failure(self):
  def fail(b):raise ValueError('corrupt')
  log=[];self.assertRaises(ValueError,drive,fail,log.append);self.assertEqual(log[-1]['status'],'failed')
 def test_bound(self):self.assertRaises(ValueError,drive,lambda b:None,lambda s:None,batch=33)
