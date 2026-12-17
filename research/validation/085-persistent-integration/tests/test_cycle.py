import unittest,tempfile,sqlite3,json,hashlib
from pathlib import Path
from cycle import run
from normalize import schema
from cache import start
class Test(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Path(self.t.name);self.db=self.p/'history';self.f=self.p/'features';self.o=self.p/'state';self.r=self.p/'archive';self.r.mkdir();c=sqlite3.connect(self.db);schema(c);c.execute('insert into metadata values(?,?)',('schema',json.dumps('gdv2-standard-082-v1')));c.commit();c.close();d='2026-12-16';m={'count':1,'sessions':{d:{'series':{}}}}
  for n in ('nifty','vix'):
   rel=f'sessions/{d}/{n}.json';p=self.r/rel;p.parent.mkdir(parents=True,exist_ok=True);b=json.dumps(dict(series=n,session=d,rows=[[start(d)+i*60,10,12,9,11] for i in range(375)])).encode();p.write_bytes(b);m['sessions'][d]['series'][n]=dict(path=rel,sha256=hashlib.sha256(b).hexdigest(),rows=375)
  (self.r/'manifest.json').write_text(json.dumps(m))
 def cycle(self,**kw):return run(self.db,self.f,self.o,self.r,batch=1,check=lambda o:{},**kw)
 def test_end_to_end(self):
  a=self.cycle();self.assertEqual(a['built'],16);self.assertEqual(a['records'],1244);b=self.cycle();self.assertEqual(b['built'],0);self.assertEqual(b['sessions_remaining'],0);self.assertFalse(b['release_certified'])
 def test_restart_after_merge(self):
  self.assertRaises(RuntimeError,self.cycle,fail_after_merge=True);a=self.cycle();self.assertEqual(a['merge']['sources_added'],0);self.assertEqual(a['built'],16);self.assertEqual(a['sessions_completed'],1)
 def test_corrupt_partition(self):
  self.cycle();c=sqlite3.connect(self.f);c.execute("update partitions set payload='{}'");c.commit();c.close();self.assertRaises(ValueError,self.cycle)
