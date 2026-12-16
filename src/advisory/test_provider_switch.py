import os, sqlite3, tempfile, unittest
from contextlib import closing
from provider_switch import *

OWNER = object()

class SwitchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "s.db")
        self.s = self.open()

    def open(self, path=None, replay=False):
        return AdvisorySwitch(path or self.path,
            verify_owner=lambda c: c is OWNER, replay=replay)

    def sql(self, query):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute(query).fetchall()

    def test_default_off_and_four_combinations(self):
        self.assertEqual(set(self.s.status().values()), {"unavailable"})
        for i, combo in enumerate(
                [(False, False), (False, True), (True, False), (True, True)]):
            s = self.open(f"{self.path}.{i}")
            for name, on in zip(PROVIDERS, combo):
                s.set_enabled(OWNER, name, on)
            for name, on in zip(PROVIDERS, combo):
                with self.subTest(combo=combo, name=name):
                    self.assertEqual(s.status()[name],
                        "available" if on else "unavailable")
                    if on:
                        s.submit(name, "q")
                        self.assertEqual(s.claim(name).provider, name)
                    else:
                        with self.assertRaises(Unavailable):
                            s.submit(name, "q")

    def test_restart_keeps_state_and_queue(self):
        self.s.set_enabled(OWNER, "claude", True)
        job = self.s.submit("claude", "q")
        s = self.open()
        self.assertEqual(s.status(),
            {"claude": "available", "chatgpt": "unavailable"})
        self.assertEqual(s.claim("claude").job_id, job)

    def test_unauthorized_change(self):
        with self.assertRaises(PermissionError):
            self.s.set_enabled("owner", "claude", True)
        self.assertEqual(self.s.status()["claude"], "unavailable")
        self.assertEqual(self.sql("SELECT action FROM audit"), [("denied",)])

    def test_audit_failure_rolls_back_state(self):
        self.sql("""CREATE TRIGGER boom BEFORE INSERT ON audit
                    BEGIN SELECT RAISE(ABORT, 'boom'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.set_enabled(OWNER, "claude", True)
        self.assertEqual(self.s.status()["claude"], "unavailable")

    def test_disable_cancels_only_that_provider(self):
        for name in PROVIDERS:
            self.s.set_enabled(OWNER, name, True)
        self.s.submit("claude", "sent")
        self.s.submit("claude", "waiting")
        self.s.submit("chatgpt", "other")
        self.s.claim("claude")
        self.s.set_enabled(OWNER, "claude", False)
        self.assertEqual(self.sql("SELECT status FROM job ORDER BY id"),
            [("abandoned",), ("cancelled",), ("queued",)])

    def test_reenable_does_not_revive_old_work(self):
        self.s.set_enabled(OWNER, "claude", True)
        self.s.submit("claude", "old")
        old = self.s.claim("claude")
        self.s.set_enabled(OWNER, "claude", False)
        self.s.set_enabled(OWNER, "claude", True)
        self.assertIsNone(self.s.complete(old.job_id, "late"))
        self.assertIsNone(self.s.claim("claude"))
        self.s.submit("claude", "new")
        new = self.s.claim("claude")
        advice = self.s.complete(new.job_id, "ok")
        self.assertFalse(advice.authoritative)
        self.assertIsNone(self.s.complete(new.job_id, "duplicate"))

    def test_replay_makes_no_calls(self):
        self.s.set_enabled(OWNER, "claude", True)
        job = self.s.submit("claude", "q")
        r = self.open(replay=True)
        for call in (lambda: r.submit("claude", "q"),
                     lambda: r.claim("claude"),
                     lambda: r.complete(job, "x")):
            with self.assertRaises(ReplayForbidden):
                call()

if __name__ == "__main__":
    unittest.main()

