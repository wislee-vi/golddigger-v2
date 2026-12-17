import json,shutil,sqlite3,tempfile,unittest
from pathlib import Path
from daily_qne import resolve_input,exact_frames,ROOT
from cache import aggregate
from partitions import ENGINE
class FailClosed(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        m=json.loads((ROOT/'manifest.json').read_text())
        self.day=m['last_finalized']
        m.update(sessions={self.day:m['sessions'][self.day]},count=1)
        self.m=m
        (self.root/'manifest.json').write_text(json.dumps(m))
        p=self.root/'sessions'/self.day;p.mkdir(parents=True)
        self.nifty=p/'nifty.json';self.vix=p/'vix.json'
        for dest in (self.nifty,self.vix):
            shutil.copyfile(ROOT/'sessions'/self.day/dest.name,dest)
    def tearDown(self):
        self.tmp.cleanup()
    def test_auth_boundary(self):
        self.m['option_quotes']=True
        (self.root/'manifest.json').write_text(json.dumps(self.m))
        with self.assertRaisesRegex(ValueError,'authority'):resolve_input(self.root)
    def test_mutated_input(self):
        with self.vix.open('ab') as f:f.write(b' ')
        with self.assertRaisesRegex(ValueError,'digest'):resolve_input(self.root)
    def test_unsealed_and_future(self):
        with self.assertRaisesRegex(ValueError,'unknown'):resolve_input(self.root,'2026-12-18')
        with self.assertRaisesRegex(ValueError,'future'):resolve_input(self.root,now=0)
    def test_stale_expected(self):
        with self.assertRaisesRegex(ValueError,'stale'):resolve_input(self.root,expected='2026-12-17')
        self.assertEqual(resolve_input(self.root,expected=self.day)[0],self.day)
    def test_missing_frame_is_only_fallback(self):
        day,asof,sources=resolve_input(self.root)
        db=self.root/'db';f=self.root/'features'
        with sqlite3.connect(db) as x:
            x.execute('create table index_bars(series text,session text,window integer,start integer,end integer,o real,h real,l real,c real)')
            x.executemany('insert into index_bars values(?,?,?,?,?,?,?,?,?)',(('nifty',day,1,*row) for row in aggregate(sources['nifty'][1],1)))
        with sqlite3.connect(f) as x:
            x.execute('create table latest(series text,session text,window integer,engine text,input_hash text)')
        self.assertIsNone(exact_frames(day,asof,sources,db,f))
        with sqlite3.connect(f) as x:
            x.execute('insert into latest values(?,?,?,?,?)',('nifty',day,1,ENGINE,'invalid-pointer'))
        with self.assertRaisesRegex(ValueError,'pointer'):exact_frames(day,asof,sources,db,f)
        with sqlite3.connect(db) as x:x.execute('update index_bars set c=c+1 where start=(select min(start) from index_bars)')
        with self.assertRaisesRegex(ValueError,'source values'):exact_frames(day,asof,sources,db,f)
    def test_pair_required(self):
        self.nifty.unlink()
        with self.assertRaises(FileNotFoundError):resolve_input(self.root)
if __name__=='__main__':unittest.main(verbosity=2)
