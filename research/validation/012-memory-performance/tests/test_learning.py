from dataclasses import replace
from datetime import datetime, timedelta
import json
import sqlite3
import tempfile
import time
import unittest

from learning import Bar, Cache, Store, propose, record
from learning.store import IST, LIBRARIES, fingerprint

T = datetime(2025, 1, 2, 9, 16, tzinfo=IST)
M = timedelta(minutes=1)
H = 'a'*64
BASE = dict(neighbors=32, radius=.02, scale=1., kernel='euclidean')


def bars(n=10):
    for i in range(n):
        end = T + timedelta(days=i//375, minutes=i%375)
        yield Bar('NIFTY', end, end, 100+i%17, fingerprint(i))


def replay(cache, stream):
    return [x for b in stream if (x := cache.push(b, b.observed_at))]


class Learning(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.addCleanup(self.store.db.close)

    def test_incremental(self):
        c = Cache(self.store)
        data = list(bars())
        first = replay(c,data[:7])
        self.assertIsNone(c.push(data[6],data[6].observed_at))
        full = first + replay(c,data[7:])
        self.assertEqual(full, replay(Cache(self.store),data))
        self.assertEqual(full[0][1]['returns'], [(101+i)/(100+i)-1 for i in range(5)])
        self.assertEqual(c.misses,5)
        self.assertEqual(full[2:],replay(Cache(self.store),data[2:]))

    def test_invalidation(self):
        stream = list(bars(14))
        original = replay(Cache(self.store),stream)
        for arg in ('schema','data','code','warmup'):
            c = Cache(self.store, **{arg:4 if arg=='warmup' else 'changed'})
            replay(c, stream)
            self.assertEqual(c.hits,0)
        stream[6] = replace(stream[6],source_hash=H)
        c = Cache(self.store)
        revised = replay(c,stream)
        self.assertEqual((c.hits,c.misses),(3,6))
        self.assertEqual(original[:1],revised[:1])
        self.assertEqual(original[7:],revised[7:])

    def test_closed(self):
        b = next(bars())
        c = Cache(self.store)
        for bar,t in [(b,T-M),(b,T+M),(replace(b,available_at=T+M),T),
                      (b,T.replace(tzinfo=None)),(replace(b,close=float('nan')),T)]:
            with self.assertRaises(ValueError):
                c.push(bar,t)
        self.assertFalse(replay(c,list(bars())[:4]+list(bars())[5:]))

    def test_corruption(self):
        replay(Cache(self.store),bars())
        self.store.db.execute("UPDATE features SET body='{}'")
        with self.assertRaises(ValueError):
            replay(Cache(self.store),bars())

    def test_labels(self):
        key, _ = replay(Cache(self.store),bars(6))[0]
        with self.assertRaises(ValueError):
            self.store.label(key,T+5*M,5,T+9*M,1,H)
        self.store.label(key,T+5*M,5,T+11*M,1,H)
        self.assertFalse(list(self.store.read('label',T+10*M)))
        self.assertEqual(next(self.store.read('label',T+11*M))['value'],1)
        self.assertEqual(key,replay(Cache(self.store),bars(6))[0][0])

    def test_memory(self):
        for kind in LIBRARIES:
            self.store.remember(kind,T,T+M,H,'v1','gap',4,'REJECTED')
            self.assertEqual(next(self.store.read(kind,T))['sessions'],4)
            self.assertFalse(list(self.store.read(kind,T+M)))

    def test_ledger(self):
        record(self.store,'r',T,'NIFTY',H,H,'rejected','gap',False)
        for sql in ('DELETE FROM records',"UPDATE records SET at='x'",
                    'INSERT OR REPLACE INTO records SELECT * FROM records'):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.db.execute(sql)
        self.assertEqual(next(self.store.read('audit',T))['reason'],'gap')

    def test_budget(self):
        def submit(n,t=T,split='development'):
            propose(self.store,t,BASE,'neighbors',n,H,split=split)
        for n in (11,12,13):
            submit(n)
        with self.assertRaises(ValueError):
            submit(14)
        tomorrow = T+1440*M
        with self.assertRaises(sqlite3.IntegrityError):
            submit(11,tomorrow)
        with self.assertRaises(ValueError):
            submit(14,tomorrow,'holdout')
        submit(14,tomorrow)
        with self.assertRaises(ValueError):
            submit(15,T)

    def test_bounds(self):
        s = Store(limit=2)
        self.addCleanup(s.db.close)
        replay(Cache(s),bars())
        self.assertEqual(s.db.execute('SELECT count(*) FROM features').fetchone()[0],2)
        for i in range(2):
            record(s,str(i),T,'NIFTY',H,H,'missed','gap',False)
        with self.assertRaises(ValueError):
            record(s,'3',T,'NIFTY',H,H,'missed','gap',False)


def benchmark():
    data = list(bars(3750))
    runs = []
    with tempfile.TemporaryDirectory() as folder:
        for phase in ('off','cold','warm'):
            store = Store(folder+'/bench.db')
            cache = Cache(None if phase == 'off' else store)
            start, cpu = time.perf_counter(), time.process_time()
            outputs = replay(cache,data)
            wall, used = time.perf_counter()-start, time.process_time()-cpu
            store.db.close()
            runs.append(dict(phase=phase,wall=wall,cpu=used,hits=cache.hits,
                             misses=cache.misses,hash=fingerprint(outputs)))
            if phase == 'off':
                expected = outputs
            else:
                assert expected == outputs and len(outputs) == 3700
                assert cache.hits == (3700 if phase == "warm" else 0)
    print(json.dumps(runs,indent=2))


if __name__ == '__main__':
    benchmark()
