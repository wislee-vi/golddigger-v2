"""Exercise the default coordinators without replacing their constructors."""
import unittest
from dataclasses import replace
from unittest.mock import patch

import test_hardening as hard
import test_unified as u
from test_risk_reconciliation import check_frozen
from integration.runner import closed_bar


class Cutoff(unittest.TestCase):
    def test_missing_held_quote(self):
        fixture = u.Unified()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        study = fixture.study()

        def missing(db, instrument, end, cutoff):
            if end == u.Z and instrument == u.I:
                return None
            return closed_bar(db, instrument, end, cutoff)

        with patch("integration.runner.closed_bar", side_effect=missing):
            result = study.run(*hard.ARGS)
        check_frozen(self, study, result, u.Z)
        self.assert_blocked(study, result, u.Z)

    def assert_blocked(self, study, result, at):
        holding = study.book.position
        later = u.Z + u.MINUTE
        at_open = later + u.MINUTE
        quote = replace(u.Q, at=at_open, available_at=at_open)
        retry = study.run(replace(u.F, at=later), u.E, u.V, {at_open: quote}, at_open)
        self.assertEqual(retry.reason, "blocked")
        self.assertFalse(retry.events)
        self.assertIs(study.book.position, holding)
        check_frozen(self, study, result, at)

    def restart(self, at):
        fixture = hard.Hardening()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        args = (*hard.ARGS[:-1], at)
        first = fixture.start()
        result = first.run(*args)
        check_frozen(self, first, result, at)
        holding = first.book.position
        first.log.close()
        reopened = fixture.start([args])
        self.assertEqual(reopened.book.position, holding)
        self.assertEqual(reopened.run(*args), result)
        self.assertEqual(len(reopened.log.history()), 1)
        self.assert_blocked(reopened, result, at)

    def test_restart_at_cutoff(self):
        self.restart(u.A)

    def test_restart_with_missing_held_quote(self):
        with patch("hardening.settlement.closed_bar", return_value=None):
            self.restart(u.Z)
