import tempfile, unittest
from prospect import *
def when(d,t):return datetime.fromisoformat(d+'T'+t+'+05:30')
class Test(unittest.TestCase):
    def setUp(self):
        self.p=protocol();self.d=self.p['first_session']
        self.t=when(self.d,'10:20:00')
        self.dir=tempfile.TemporaryDirectory();self.path=Path(self.dir.name)/'events.sqlite3'
        begin,decision,_=bounds(self.d)
        self.rows=[[begin+i*60,100+i,100+i,100+i,100+i] for i in range(375)]
        cols=list(zip(*self.rows[:I+1]))
        self.raw=canonical(dict(zip(('timestamp','open','high','low','close'),cols))).encode()
    def tearDown(self):self.dir.cleanup()
    def go(self):return issue(self.path,self.p,lambda:self.t,lambda d:self.raw)
    def test_before_after_and_timezone(self):
        for hh in ('10:16:04','10:36:00','11:30:00'):
            with self.assertRaisesRegex(ValueError,'window'):
                issue(self.path,self.p,lambda:when(self.d,hh),lambda d:self.fail('unexpected RPC'))
        with self.assertRaisesRegex(ValueError,'window'):
            issue(self.path,self.p,lambda:when('2026-12-17','10:20:00'),lambda d:self.fail('unexpected RPC'))
    def test_issue_before_and_once(self):
        r=self.go();assert set(r['models'])==set(MODELS)
        self.assertFalse(r['execution_authority'])
        self.assertEqual(r,issue(self.path,self.p,lambda:self.t,lambda d:self.fail('duplicate RPC')))
        with connect(self.path,self.p) as c:
            with self.assertRaises(sqlite3.DatabaseError):c.execute('delete from issue')
    def test_late_transaction_rolls_back(self):
        seq=iter([self.t,self.t,when(self.d,'10:35:59'),when(self.d,'10:36:00')])
        with self.assertRaisesRegex(ValueError,'window'):
            issue(self.path,self.p,lambda:next(seq),lambda d:self.raw)
        with connect(self.path,self.p) as c:self.assertEqual(len(verified(c,self.p)[0]),0)
    def test_gap_and_reordered(self):
        v=json.loads(self.raw)
        for k in v:v[k]=v[k][1:]
        with self.assertRaisesRegex(ValueError,'candles'):parse(canonical(v).encode(),self.d)
        v=json.loads(self.raw);v['timestamp'][20],v['timestamp'][21]=v['timestamp'][21],v['timestamp'][20]
        with self.assertRaisesRegex(ValueError,'unordered'):parse(canonical(v).encode(),self.d)
    def test_outcome_maturity_and_revised_prefix(self):
        self.go()
        with self.assertRaisesRegex(ValueError,'not matured'):
            outcome(self.path,self.p,self.d,lambda:when(self.d,'10:36:04'),lambda d:self.fail('premature sealed read'))
        changed=[x[:] for x in self.rows];changed[4][4]+=1
        with self.assertRaisesRegex(ValueError,'prefix differs'):
            outcome(self.path,self.p,self.d,lambda:when(self.d,'16:00:00'),lambda d:(changed,'b'*64))
        s=outcome(self.path,self.p,self.d,lambda:when(self.d,'16:00:00'),lambda d:(self.rows,'a'*64))
        self.assertEqual(s['labels'],{'ML01':'up','ML02':'yes','ML03':False,'ML04':False})
        self.assertEqual(s,outcome(self.path,self.p,self.d,lambda:when(self.d,'16:00:00'),lambda d:self.fail('duplicate score')))
    def test_protocol_pin(self):
        t=Path(self.dir.name)/'bad';t.write_text('{}')
        with self.assertRaisesRegex(ValueError,'checksum|protocol mismatch'):protocol(t)
if __name__=='__main__':unittest.main(verbosity=2)
