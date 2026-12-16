import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from causal_shadow import CausalShadow
from features import IST
from neural_fabric import Journal
from native_handoff import research_replay
START = int(datetime(2026,12,11,9,15,tzinfo=IST).timestamp())
NOW = START + 61*60
ASOF = datetime.fromtimestamp(NOW,IST).isoformat()
ROWS = [(START+60*i,100+i,102+i,99+i,101+i) for i in range(64)]

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.replay,self.j = research_replay()
        self.addCleanup(self.j.close)

    def run_cycle(self):
        return self.replay.synthetic("join", ROWS, NOW, NOW)

    def test_same_native_result_and_records(self):
        base = Journal(":memory:")
        self.addCleanup(base.close)
        old = CausalShadow(base).synthetic("join", ROWS, NOW, NOW)
        new = self.run_cycle()
        self.assertEqual(old,new)
        self.assertEqual(list(base.replay(ASOF)), list(self.j.replay(ASOF)))
        self.assertEqual(new["abstentions"],12)
        self.assertFalse(new["decision_authority"])

    def test_insert_failure_rolls_back_whole_native_cycle(self):
        self.j.db.execute("CREATE TEMP TRIGGER fail_after_first BEFORE INSERT ON events "
                          "WHEN (SELECT count(*) FROM events)>0 "
                          "BEGIN SELECT RAISE(ABORT,'fixture mid-cycle failure'); END")
        with self.assertRaisesRegex(sqlite3.IntegrityError,"fixture mid-cycle failure"):
            self.run_cycle()
        self.assertEqual(list(self.j.replay(ASOF)),[])
        self.j.db.execute("DROP TRIGGER fail_after_first")
        self.assertTrue(self.run_cycle()["committed"])
        self.assertEqual(len(list(self.j.replay(ASOF))),12)

    def test_update_delete_replace_refused(self):
        self.run_cycle()
        prior=list(self.j.replay(ASOF))
        for statement in ("UPDATE events SET body='bad'", "DELETE FROM events",
                          "INSERT OR REPLACE INTO events(id,received,body,digest) "
                          "SELECT id,received,body,digest FROM events WHERE seq=1"):
            with self.subTest(statement=statement),self.assertRaisesRegex(sqlite3.IntegrityError,"append-only"):
                with self.j.db:
                    self.j.db.execute(statement)
        self.assertEqual(prior,list(self.j.replay(ASOF)))

    def test_retry_and_restart_keep_one_cycle(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"research.sqlite"
            a,j=research_replay(path)
            try:
                self.assertTrue(a.synthetic("join",ROWS,NOW,NOW)["committed"])
                prior=list(j.replay(ASOF))
            finally:j.close()
            b,j=research_replay(path)
            try:
                self.assertFalse(b.synthetic("join",ROWS,NOW,NOW)["committed"])
                self.assertEqual(prior,list(j.replay(ASOF)))
            finally:j.close()

    def test_head_failure_leaves_no_records(self):
        with patch.object(type(self.replay.engine),"evaluate",side_effect=ValueError("fixture head failed")):
            with self.assertRaisesRegex(ValueError,"fixture head failed"):
                self.run_cycle()
        self.assertEqual(list(self.j.replay(ASOF)),[])

    def test_trigger_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"drift.sqlite"
            a,j=research_replay(p)
            try:
                j.db.execute("DROP TRIGGER gdv2_events_no_update")
                j.db.execute("CREATE TRIGGER gdv2_events_no_update BEFORE UPDATE ON events BEGIN SELECT 1; END")
            finally:j.close()
            with self.assertRaisesRegex(ValueError,"trigger mismatch"):
                research_replay(p)

