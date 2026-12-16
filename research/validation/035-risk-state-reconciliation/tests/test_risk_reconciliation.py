"""Real staged coordinators and synthetic builders. No copied assertions."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

ROOT = Path("/srv/gdv2-research/validation")
for number in (*range(3, 14), 17, 21, 26):
    folder, = ROOT.glob(f"{number:03}-*")
    sys.path.append(str(folder))
    if number in (9, 13, 17, 21, 26):
        sys.path.append(str(folder / "tests"))

import test_hardening as hard
import test_risk_stress as stress
import test_unified as u
from core import contracts as c
from integration.runner import closed_bar, digest
from risk_reconciliation import HardenedCoordinator, UnifiedCoordinator, freeze_cutoff


class Regression026(stress.Integration):
    def setUp(self):
        # Only redirect the fixture constructor. Inherit all 026 tests intact.
        self.enterContext(patch.object(u, "Coordinator", UnifiedCoordinator))


class Risk026(stress.Stress):
    """Unchanged standalone WP04 stress matrix."""


class Recovery021(hard.Hardening):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(hard, "Coordinator", HardenedCoordinator))

    def test_frozen_retry_and_restart(self):
        args = (*hard.ARGS[:-1], u.A)
        s = self.start()
        result = s.run(*args)
        check_frozen(self, s, result, u.A)
        held = s.book.position
        self.assertEqual(s.run(*args), result)
        self.assertIs(s.book.position, held)
        s.log.close()
        t = self.start([args])
        self.assertEqual(t.book.position, held)
        self.assertEqual(t.run(*args), result)
        check_frozen(self, t, result, u.A)
        self.assertEqual(len(t.log.history()), 1)
        with self.assertRaises(ValueError):
            t.run(*args[:3], {}, u.A)
        self.assertEqual(t.run(replace(u.F, at=u.Z), *args[1:4], u.Z).reason, "blocked")

    def test_missing_close(self):
        with patch("hardening.settlement.closed_bar", return_value=None):
            s = self.start()
            check_frozen(self, s, s.run(*hard.ARGS), u.Z)


def check_frozen(test, s, result, at):
    b = s.book
    entry, = result.events
    state = b.position.state
    test.assertEqual(result.reason, "unresolved")
    test.assertIsNone(result.net)
    test.assertTrue(s.engine.blocked and s.state.unresolved)
    test.assertFalse(b.mark_valid)
    test.assertEqual(state.status, c.Status.UNRESOLVED)
    test.assertEqual(state.reason_codes, (c.Reason.MISSING_QUOTE,))
    test.assertEqual((state.timestamp, state.available_at, b.last, s.engine.clock), (at,)*4)
    test.assertEqual((state.position, state.entry), (entry.position, entry.price))
    test.assertEqual(s.state.opened, entry)
    test.assertEqual((b.closed.equity, b.marked.equity, s.state.equity), (100000,)*3)
    test.assertEqual((sum(b.entries.values()), sum(b.losses.values())), (1, 0))
    test.assertIsNone(b.last_exit)
    source = (["cutoff-v1", b.candidate, entry.position.position_id,
               entry.source_hash, entry.source_hash, b.last.isoformat(), at.isoformat()]
              if at == u.A else ["missing", b.last.isoformat()])
    test.assertEqual(state.source_hash, digest(source))


class Boundaries(unittest.TestCase):
    def study(self):
        fixture = u.Unified()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        with patch.object(u, "Coordinator", UnifiedCoordinator):
            return fixture.study()

    def test_entry_only(self):
        s = self.study()
        with patch("integration.runner.closed_bar", wraps=closed_bar) as bars:
            check_frozen(self, s, s.run(*hard.ARGS[:-1], u.A), u.A)
            self.assertTrue(all(call.args[2] <= u.T for call in bars.call_args_list))

    def test_missing_close(self):
        s = self.study()
        def missing(db, instrument, end, cutoff):
            return None if end == u.Z else closed_bar(db, instrument, end, cutoff)

        with patch("integration.runner.closed_bar", side_effect=missing):
            check_frozen(self, s, s.run(*hard.ARGS), u.Z)

    def test_no_entry_quote(self):
        s = self.study()
        self.assertEqual(s.run(u.F, u.E, u.V, {}, u.A).reason, "unavailable_entry")
        self.assertIsNone(s.book.position)
        self.assertIsNone(s.book.pending)

    def test_breach_is_not_cutoff(self):
        s = self.study()
        r = s.run(u.F, u.E, u.V, {u.A: replace(u.Q, price=130)}, u.A)
        self.assertEqual(r.reason, "exit_pending")
        h = s.book.position
        self.assertTrue(h.breached_plan and s.state.exit_pending and s.engine.blocked)
        self.assertEqual(h.state.status, c.Status.EXIT_PENDING)
        with self.assertRaises(ValueError):
            freeze_cutoff(s.book, h.state.position, u.A, u.H)
        self.assertIs(s.book.position, h)

    def test_after_mark_atomic_and_sticky(self):
        b = stress.book()
        entry, _ = stress.enter(b)
        ref = entry.position
        at = stress.T + 2*stress.M
        b.observe(ref, at, stress.S, 120, True, 105)
        before = b.position
        curves = b.closed, b.marked
        counts = [b.entries, b.losses, b.streak, b.daily, b.weekly, b.handovers]
        saved = [x.copy() for x in counts]
        for pos, when, source in [(None, at, u.H), (ref, at-stress.M, u.H),
                                  (ref, at+stress.M, u.H), (ref, at, "bad")]:
            with self.assertRaises(ValueError):
                freeze_cutoff(b, pos, when, source)
            self.assertIs(b.position, before)
            self.assertTrue(b.mark_valid)
        source = digest(["fixture", stress.S])
        frozen = freeze_cutoff(b, ref, at, source)
        self.assertIs(freeze_cutoff(b, ref, at, source), frozen)
        self.assertEqual(replace(b.position, state=before.state), before)
        self.assertEqual(frozen.stop, 105)
        self.assertFalse(b.mark_valid)
        with self.assertRaises(ValueError):
            freeze_cutoff(b, ref, at, stress.S)
        later = at + stress.M
        with self.assertRaises(ValueError):
            b.observe(ref, later, stress.S, 110, True)
        with self.assertRaises(ValueError):
            b.fill(replace(entry, action=c.Action.EXIT, timestamp=later, available_at=later))
        self.assertFalse(stress.decide(b, later, stress.PE)[0].approved)
        self.assertEqual((b.closed, b.marked), curves)
        self.assertEqual(counts, saved)
