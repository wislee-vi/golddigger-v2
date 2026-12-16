import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from cache_v2.engine import fixture, replay, VECTOR


class CacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'test.db'
        self.bars = fixture('synthetic')[0][:100]

    def run_mode(self, mode='bypass', **kw):
        return replay(self.bars, 'test', 'one', self.path, mode=mode, batch=16, **kw)

    def test_modes(self):
        expected = self.run_mode()[0]
        self.assertFalse(self.path.exists())
        self.assertEqual(self.run_mode('cold'), (expected, 0, 5))
        self.assertEqual(self.run_mode('warm'), (expected, 70, 0))
        self.assertEqual(self.run_mode('resume'), (expected, 70, 0))
        with self.assertRaises(FileExistsError):
            self.run_mode('cold')

    def test_restart_and_rollback(self):
        def stop(n):
            self.assertEqual(n, 16)
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            self.run_mode('cold', after_commit=stop)
        with self.assertRaises(ValueError):
            self.run_mode('warm')
        with self.assertRaises(ValueError):
            self.run_mode('resume', code='new')
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TRIGGER fail BEFORE INSERT ON items
                       WHEN (SELECT count(*) FROM items)=20
                       BEGIN SELECT RAISE(ABORT,'partial'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                self.run_mode('resume')
            self.assertEqual(db.execute('SELECT count(*) FROM items').fetchone(), (16,))
            self.assertEqual(db.execute('SELECT n FROM progress').fetchone(), (16,))
            db.execute('DROP TRIGGER fail')
        self.assertEqual(self.run_mode('resume'), (self.run_mode()[0], 16, 4))

    def test_corruption(self):
        self.run_mode('cold')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE items SET v=zeroblob(48)')
        with self.assertRaisesRegex(ValueError, 'corruption'):
            self.run_mode('warm')

    def test_identity_and_causality(self):
        out = self.run_mode('cold')[0]
        for kw in (dict(schema='s'), dict(code='c')):
            self.assertNotEqual(self.run_mode(**kw)[0][0][1], out[0][1])
        for name, version in [('other','one'), ('test','two')]:
            self.assertNotEqual(replay(self.bars,name,version)[0][0][1], out[0][1])
        b = self.bars[50]
        for change in (dict(close=b.close+1), dict(source='0'*64), dict(available=b.end+1)):
            self.bars[50] = replace(b, **change)
            new = self.run_mode()[0]
            self.assertEqual([i for i in range(70) if new[i]!=out[i]], list(range(20,51)))
            with self.assertRaises(ValueError):
                self.run_mode('resume')

    def test_gap_and_invalid(self):
        del self.bars[40]
        self.assertEqual(len(self.run_mode()[0]), 39)
        b = self.bars[0]
        for change in (dict(available=b.end-1), dict(available=b.end+60),
                       dict(close=float('nan')), dict(end=b.end+60,available=b.end+60)):
            self.bars[0] = replace(b, **change)
            with self.assertRaises(ValueError):
                self.run_mode()

    def test_flat_and_warmup(self):
        self.bars = [replace(b, close=1) for b in self.bars[:31]]
        out = self.run_mode()[0]
        self.assertEqual(VECTOR.unpack(out[0][2]), (0,0,0,0,0,.5))
        self.bars.pop()
        self.assertEqual(self.run_mode('cold'), ([],0,0))

    def test_process_exit(self):
        import subprocess
        import sys
        script = """
import os, sys
from cache_v2.engine import fixture, replay
replay(fixture('synthetic')[0][:100], 'test', 'one', sys.argv[1],
       mode='cold', batch=23, after_commit=lambda n: os._exit(17))
"""
        proc = subprocess.run([sys.executable, '-B', '-c', script, str(self.path)])
        self.assertEqual(proc.returncode, 17)
        self.assertEqual(self.run_mode('resume'), (self.run_mode()[0], 23, 3))
