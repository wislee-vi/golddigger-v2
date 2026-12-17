import unittest,tempfile,json,hashlib
from pathlib import Path
from fast_cache import FastCache
from cache import start
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.m={'count':0,'sessions':{}};self.c=FastCache(self.root)
 def day(self,d):
  self.m['sessions'][d]={'series':{}};self.m['count']=len(self.m['sessions'])
  for n in ('nifty','vix'):
   p=self.root/f'sessions/{d}/{n}.json';p.parent.mkdir(parents=True,exist_ok=True);raw=json.dumps({'series':n,'session':d,'rows':[[start(d)+60*i,10,12,9,11] for i in range(375)]}).encode();p.write_bytes(raw);self.m['sessions'][d]['series'][n]={'path':str(p.relative_to(self.root)),'sha256':hashlib.sha256(raw).hexdigest(),'rows':375}
  self.publish()
 def publish(self): (self.root/'manifest.json').write_text(json.dumps(self.m))
 def test_increment(self):
  self.day('2026-12-15');self.assertEqual(self.c.refresh()['added'],1);before=self.c.snapshot.groups[('nifty','2026-12-15',5)];self.day('2026-12-16');self.assertEqual(self.c.refresh()['added'],1);self.assertIs(before,self.c.snapshot.groups[('nifty','2026-12-15',5)]);self.assertTrue(self.c.refresh()['unchanged'])
 def test_asof(self):
  d='2026-12-15';self.day(d);self.c.refresh();self.assertEqual(self.c.query('nifty',d,5,start(d)+299),[]);self.assertEqual(len(self.c.query('nifty',d,5,start(d)+300)),1)
 def test_atomic_reject(self):
  self.day('2026-12-15');self.c.refresh();old=self.c.snapshot;self.day('2026-12-16');(self.root/'sessions/2026-12-16/vix.json').write_text('{}');self.assertRaises(ValueError,self.c.refresh);self.assertIs(self.c.snapshot,old)
 def test_revision(self):
  d='2026-12-15';self.day(d);self.c.refresh();self.m['sessions'][d]['series']['nifty']['sha256']='0'*64;self.publish();self.assertRaises(ValueError,self.c.refresh)
 def test_regression(self):
  self.day('2026-12-15');self.c.refresh();self.m={'count':0,'sessions':{}};self.publish();self.assertRaises(ValueError,self.c.refresh)
 def test_mutability(self):
  d='2026-12-15';self.day(d);self.c.refresh();a=self.c.query('nifty',d,1,start(d)+60);a.clear();self.assertEqual(len(self.c.query('nifty',d,1,start(d)+60)),1)
