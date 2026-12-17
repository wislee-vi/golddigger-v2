import unittest,tempfile,json,hashlib,sqlite3
from pathlib import Path
from increment import merge
from normalize import schema
from cache import start
class Test(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.db=self.root/'x.sqlite';c=sqlite3.connect(self.db);schema(c);c.execute('insert into metadata values(?,?)',('schema',json.dumps('gdv2-standard-082-v1')));c.commit();c.close();self.m={'sessions':{},'count':0}
 def day(self,d):
  self.m['sessions'][d]={'series':{}};self.m['count']=len(self.m['sessions'])
  for n in ('nifty','vix'):
   rel=f'sessions/{d}/{n}.json';p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);b=json.dumps(dict(series=n,session=d,rows=[[start(d)+i*60,10,12,9,11] for i in range(375)])).encode();p.write_bytes(b);self.m['sessions'][d]['series'][n]=dict(path=rel,sha256=hashlib.sha256(b).hexdigest(),rows=375)
  self.publish()
 def publish(self):(self.root/'manifest.json').write_text(json.dumps(self.m))
 def test_append_noop(self):
  self.day('2026-12-16');r=merge(self.db,self.root);self.assertEqual(r['minute_rows_added'],750);self.assertEqual(r['derived_rows'],494);self.assertEqual(merge(self.db,self.root)['sources_added'],0)
  with sqlite3.connect(self.db) as c:self.assertEqual(c.execute('select count(*) from index_bars').fetchone()[0],1244)
 def test_atomic(self):
  self.day('2026-12-16');(self.root/'sessions/2026-12-16/vix.json').write_text('{}');self.assertRaises(ValueError,merge,self.db,self.root)
  with sqlite3.connect(self.db) as c:self.assertEqual(c.execute('select count(*) from source').fetchone()[0],0)
 def test_revision(self):
  self.day('2026-12-16');merge(self.db,self.root);self.m['sessions']['2026-12-16']['series']['nifty']['sha256']='0'*64;self.publish();self.assertRaises(ValueError,merge,self.db,self.root)
