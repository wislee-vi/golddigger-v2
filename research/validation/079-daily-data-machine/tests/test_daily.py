import unittest,tempfile,json,hashlib,sqlite3
from pathlib import Path
from cache import start,WINDOWS,aggregate
from daily import merge
class Daily(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.base=self.root/'base.sqlite';self.out=self.root/'out.sqlite';self.man={'count':0,'sessions':{}};self.day('2026-12-15');d='2026-12-15';c=sqlite3.connect(self.base);c.executescript('CREATE TABLE bars(series TEXT,session TEXT,window INT,start INT,end INT,o REAL,h REAL,l REAL,c REAL,PRIMARY KEY(series,session,window,start));CREATE TABLE options(x INT);CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);');src={};total=0
  for n,e in self.man['sessions'][d]['series'].items():
   src[e['path']]=e['sha256'];rows=json.loads((self.root/e['path']).read_text())['rows']
   for w in WINDOWS:
    vals=[(n,d,w,*r) for r in aggregate(rows,w)];c.executemany('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?)',vals);total+=len(vals)
  c.executemany('INSERT INTO metadata VALUES(?,?)',[(k,json.dumps(v)) for k,v in dict(source_hashes=src,aggregated_rows=total,option_rows=0).items()]);c.commit();c.close()
 def day(self,d):
  self.man['sessions'][d]={'series':{}};self.man['count']=len(self.man['sessions'])
  for n in ('nifty','vix'):
   p=self.root/f'sessions/{d}/{n}.json';p.parent.mkdir(parents=True,exist_ok=True);b=json.dumps(dict(series=n,session=d,rows=[[start(d)+i*60,10,12,9,11] for i in range(375)])).encode();p.write_bytes(b);self.man['sessions'][d]['series'][n]=dict(path=str(p.relative_to(self.root)),sha256=hashlib.sha256(b).hexdigest(),rows=375)
  self.publish()
 def publish(self):(self.root/'manifest.json').write_text(json.dumps(self.man))
 def test_merge_and_repeat(self):
  before=self.base.read_bytes();self.day('2026-12-16');r=merge(self.base,self.out,self.root);self.assertEqual(r['added_sessions'],1);self.assertEqual(r['rows_added'],1244);self.assertEqual(merge(self.base,self.out,self.root)['state'],'unchanged');self.assertEqual(before,self.base.read_bytes())
 def test_revision(self):
  merge(self.base,self.out,self.root);old=self.out.read_bytes();self.man['sessions']['2026-12-15']['series']['nifty']['sha256']='0'*64;self.publish();self.assertRaises(ValueError,merge,self.base,self.out,self.root);self.assertEqual(old,self.out.read_bytes())
 def test_partial_failure(self):
  merge(self.base,self.out,self.root);old=self.out.read_bytes();self.day('2026-12-16');(self.root/'sessions/2026-12-16/vix.json').write_text('{}');self.assertRaises(ValueError,merge,self.base,self.out,self.root);self.assertEqual(old,self.out.read_bytes())
 def test_no_overwrite_base(self):self.assertRaises(ValueError,merge,self.base,self.base,self.root)
