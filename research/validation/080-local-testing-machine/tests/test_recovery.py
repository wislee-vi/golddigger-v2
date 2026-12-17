import unittest,sqlite3,fcntl
from test_daily import Daily
from daily import merge
class Recovery(Daily):
 def test_corrupt_count_noop(self):
  merge(self.base,self.out,self.root)
  with sqlite3.connect(self.out) as c:c.execute('delete from bars where rowid in (select rowid from bars limit 1)')
  with self.assertRaisesRegex(ValueError,'row count'):merge(self.base,self.out,self.root)
 def test_writer_contention(self):
  with (self.root/'.merge.lock').open('a') as f:
   fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with self.assertRaises(BlockingIOError):merge(self.base,self.out,self.root)
  self.assertFalse(self.out.exists());self.assertEqual(merge(self.base,self.out,self.root)['state'],'merged')
