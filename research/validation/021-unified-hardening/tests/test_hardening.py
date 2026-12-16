"""Only the staged synthetic builders supply study inputs."""
import unittest
from dataclasses import replace
from unittest.mock import patch

import test_unified as u
from hardening import Coordinator
from learning import Store

ARGS = (u.F, u.E, u.V, {u.A: u.Q}, u.Z)


class Hardening(unittest.TestCase):
    def setUp(self):
        self.fixture = u.Unified()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.path = self.fixture.fixture.root / "journal.db"

    def start(self, history=(), **options):
        if not hasattr(self, "engine"):
            self.engine = self.fixture.study(**options).engine
        store = Store()
        self.addCleanup(store.db.close)
        s = Coordinator(self.engine.db, u.H, self.engine.memory, 400, store,
                        path=self.path, study="fixture", history=history)
        self.addCleanup(s.log.close)
        return s

    def test_restart(self):
        s = self.start()
        r = s.run(*ARGS)
        self.assertEqual(r.net, 19400)
        s.log.close()
        t = self.start([ARGS])
        self.assertEqual(t.run(*ARGS), r)
        self.assertEqual(t.state.last_fill, t.book.last_exit)
        self.assertEqual(t.book.closed.equity, 119400)
        self.assertEqual(len(t.log.history()), 1)
        with self.assertRaises(ValueError):
            self.start()
        with self.assertRaises(ValueError):
            self.start([(*ARGS[:3], {}, u.Z)])

    def test_loss(self):
        s = self.start(low=89)
        self.assertEqual(s.run(*ARGS).net, -4480)
        self.assertEqual(s.state.losses, (1, 0))
        self.assertEqual(s.state.daily, s.book.daily[u.T.date()])

    def test_cutoff(self):
        args = (*ARGS[:-1], u.A)
        with patch("hardening.settlement.closed_bar", side_effect=AssertionError):
            self.assertEqual(self.start().run(*args).reason, "unresolved")
        t = self.start([args])
        self.assertTrue(t.state.unresolved)
        self.assertEqual(t.state.opened.position, t.book.position.state.position)
        self.assertEqual(t.run(replace(u.F, at=u.Z), *ARGS[1:]).reason, "blocked")

    def test_gap(self):
        with patch("hardening.settlement.closed_bar", return_value=None):
            s = self.start()
            self.assertEqual(s.run(*ARGS).reason, "unresolved")
            self.assertFalse(s.book.mark_valid)
            self.assertTrue(s.engine.blocked)

    def test_interrupted(self):
        s = self.start()
        with patch("hardening.settlement.settle", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                s.run(*ARGS)
        self.assertTrue(s.book.position)
        with self.assertRaises(ValueError):
            self.start([ARGS])

    def test_tamper(self):
        s = self.start()
        s.run(*ARGS)
        with s.log.db:
            s.log.db.execute("DELETE FROM log")
        with self.assertRaises(ValueError):
            self.start()

    def test_late(self):
        s = self.start(late=True)
        self.assertEqual(s.run(*ARGS).reason, "missing_or_mismatched_signal")
        self.assertIsNone(s.book.pending)

    def test_retry_conflict_and_future_isolation(self):
        class Guard:
            def get(self, at):
                if at != u.A:
                    raise AssertionError("unexpected read")
                return u.Q

        s = self.start()
        s.run(u.F, u.E, u.V, Guard(), u.Z + u.MINUTE)
        with self.assertRaises(ValueError):
            s.run(u.F, u.E, u.V, {}, u.Z + u.MINUTE)
        self.assertEqual(len(s.log.history()), 1)

    def test_divergence_freezes(self):
        s = self.start()
        s.book.entries[u.T.date(), u.I.side] += 1
        with self.assertRaisesRegex(ValueError, "book divergence"):
            s.run(*ARGS)
        self.assertTrue(s.engine.blocked)
        with self.assertRaises(ValueError):
            self.start()

    def test_breach_restart(self):
        args = (*ARGS[:3], {u.A: replace(u.Q, price=130)}, u.Z)
        s = self.start()
        self.assertEqual(s.run(*args).reason, "exit_pending")
        t = self.start([args])
        self.assertTrue(t.state.exit_pending and t.engine.blocked)
        self.assertEqual(t.state.opened.position, t.book.position.state.position)

    def test_multiple_records_and_stale_writer(self):
        s = self.start()
        stale = self.start()
        prior = (replace(u.F, at=u.T-u.MINUTE, legs=()), None, None, {}, u.T-u.MINUTE)
        s.run(*prior)
        with self.assertRaisesRegex(ValueError, "stale writer"):
            stale.run(*ARGS)
        s.run(*ARGS)
        t = self.start([prior, ARGS])
        self.assertEqual(t.state.equity, 119400)
        self.assertEqual(t.state.entries, (1, 0))
        with self.assertRaises(ValueError):
            self.start([ARGS, prior])
