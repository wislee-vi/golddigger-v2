import unittest,sqlite3,tempfile,json
from pathlib import Path
from cache import aggregate,validate_ohlc,query,build,read,sha,start
class CacheTests(unittest.TestCase):
 def test_aggregation(self):
  a=[(60*i,10+i,12+i,9+i,11+i) for i in range(7)];self.assertEqual(list(aggregate(a,3)),[(0,180,10,14,9,13),(180,360,13,17,12,16)])
 def test_bad_ohlc(self):
  for x in ([1,2,3,4],[1,float('nan'),1,1],[0,1,0,1]):
   with self.assertRaises(ValueError):validate_ohlc(x)
 def test_future_exclusion(self):
  c=sqlite3.connect(':memory:');c.execute('CREATE TABLE bars(series,session,window,start,end,o,h,l,c)');c.executemany('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?)',[('nifty','x',1,i,i+60,1,2,1,2) for i in (0,60,120)]);self.assertEqual(len(query(c,'nifty','x',1,119)),1);self.assertEqual(len(query(c,'nifty','x',1,120)),2)
 def test_hash_rejection(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x';p.write_text('{}');self.assertEqual(read(p,sha(b'{}'))[0],{})
   with self.assertRaises(ValueError):read(p,'0'*64)
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x';p.write_bytes(b'old')
   with self.assertRaises(FileExistsError):build(p)
   self.assertEqual(p.read_bytes(),b'old')
