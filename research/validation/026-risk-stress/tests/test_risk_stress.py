import unittest
from dataclasses import replace
from fractions import Fraction as F

import test_unified as u
from core import contracts as c
from risk_stress.study import (CE, PE, DAY, M, PROFILES, S, T, book, decide,
                               enter, gaps, meta, trade)


class Stress(unittest.TestCase):
    def test_gap_matrix(self):
        rows = list(gaps())
        self.assertEqual(len(rows), 12)
        for r in rows:
            with self.subTest(profile=r["profile"], exit=r["exit"]):
                q = dict(zip(PROFILES, (400, 50, 150, 300)))[r["profile"]]
                loss = (F("100.5") - F(str(r["exit"]))) * q + 100
                risk = F("10.95") * q + 100
                self.assertEqual((r["units"], r["planned"], r["loss"], r["net_R"]),
                                 (q, risk, loss, -loss/risk))
                self.assertLessEqual(risk, r["allowance"])
                self.assertEqual(r["closed_dd"], loss/100000)
                self.assertEqual(r["over_plan"], loss-risk)

    def test_cash_only(self):
        for profile in PROFILES:
            b = book(profile, slip=0)
            # One lot risks only 150 but requires 100100 cash.
            self.assertFalse(decide(b, entry=2000, stop=1999, target=2200)[0].approved)
            self.assertEqual(decide(b, T+M, entry=1998, stop=1997, target=2200)[0].quantity, 50)

    def test_side_and_strategy(self):
        b = book()
        for n, leg in enumerate((CE, PE, CE)):
            p, net, _ = trade(b, T+32*n*M, leg)
            self.assertLess(net, 0)  # gross gain of 0.10 per unit
            self.assertEqual(p.allowance, (5000, 3750, 2500)[n])
        self.assertEqual(b.streak[T.date(), "trend"], 3)
        self.assertEqual(decide(b, T+96*M)[2], "side_cap")
        self.assertFalse(decide(b, T+97*M, PE)[0].approved)
        self.assertTrue(decide(b, T+98*M, PE, strategy="other")[0].approved)

    def test_side_losses_survive_win(self):
        b = book()
        for n, price in enumerate((100.6, 110, 100.6)):
            trade(b, T+32*n*M, price=price)
        self.assertEqual(b.streak[T.date(), "trend"], 1)
        self.assertEqual(decide(b, T+96*M)[2], "side_cap")
        self.assertTrue(decide(b, T+DAY)[0].approved)

    def test_entry_count(self):
        b = book()
        for n in range(6):
            trade(b, T+32*n*M, price=110)
        self.assertEqual(decide(b, T+192*M)[2], "side_cap")
        self.assertTrue(decide(b, T+193*M, PE)[0].approved)

    def test_cooldowns(self):
        for delay in (15, 30):
            b = book()
            trade(b)
            close = b.last_exit
            at = close.timestamp + delay*M
            intent = None
            if delay == 15:
                intent = c.HandoverIntent(**meta(at-2*M, c.Reason.HANDOVER),
                                          position=close.position, target=PE, expires_at=at+3*M)
            self.assertEqual(decide(b, at-M, PE, intent=intent)[2], "cooldown")
            self.assertTrue(decide(b, at, PE, intent=intent)[0].approved)

    def test_week(self):
        for price, friday in ((65, 50), (50, 0)):
            b = book()
            trade(b, price=price)
            self.assertFalse(decide(b, T+32*M, PE)[0].approved)
            d = decide(b, T+DAY)[0]
            self.assertEqual(d.quantity, friday)
            if d.approved:
                b.cancel(d.opportunity_id)
            self.assertEqual(decide(b, T+4*DAY)[0].quantity, 400)
            self.assertEqual(b.weekly[T.date().isocalendar()[:2]], (price-F("100.5"))*400-100)

    def test_drawdown_boundaries(self):
        from risk.risk import band
        for pct in range(2, 6):
            threshold = F(pct, 100)
            self.assertEqual(band(threshold - F(1, 100000)), F(6-pct, 4))
            self.assertEqual(band(threshold), F(5-pct, 4))

    def test_gap_mark_before_confirmation(self):
        b = book()
        event, plan = enter(b)
        state = b.observe(event.position, T+2*M, S, 50, True)
        self.assertEqual(state.status, c.Status.EXIT_PENDING)
        self.assertEqual((b.closed.equity, b.marked.equity), (100000, 79600))
        _, net, multiple = b.fill(replace(event, action=c.Action.EXIT, price=49.75,
                                         timestamp=T+3*M, available_at=T+3*M))
        self.assertEqual((net, multiple), (-20400, -20400/plan.risk))
        self.assertEqual(b.closed, b.marked)

    def test_closed_stop_persists(self):
        for profile in PROFILES:
            b = book(profile)
            trade(b, price=1)
            self.assertGreaterEqual(b.closed.drawdown, F(1, 20))
            self.assertEqual(decide(b, T+4*DAY)[0].approved, profile == "baseline")

    def test_stop_and_mark(self):
        b = book()
        ref = enter(b)[0].position
        b.observe(ref, T+2*M, S, 120, True, 105)
        with self.assertRaises(ValueError):
            b.observe(ref, T+3*M, S, 110, True, 104)
        self.assertEqual(b.position.state.stop, 105)
        state = b.observe(ref, T+3*M, S, 104, True, 106)
        self.assertEqual((state.status, state.stop), (c.Status.EXIT_PENDING, 105))
        self.assertEqual(b.closed.worst, 0)
        self.assertEqual(b.marked.worst, F(6368, 107460))
        self.assertEqual(b.observe(ref, T+4*M, S, 120, True).status, c.Status.EXIT_PENDING)

    def test_replays(self):
        b = book()
        d = decide(b)[0]
        self.assertFalse(decide(b)[0].approved)
        b.cancel(d.opportunity_id)
        self.assertFalse(decide(b)[0].approved)
        event, _ = enter(b, T+M)
        with self.assertRaises(ValueError):
            b.fill(event)
        self.assertEqual(b.entries[T.date(), CE.side], 1)
        close = replace(event, action=c.Action.EXIT, timestamp=T+3*M, available_at=T+3*M)
        b.fill(close)
        with self.assertRaises(ValueError):
            b.fill(close)
        self.assertEqual((b.closed.equity, b.losses[T.date(), CE.side]), (99900, 1))

    def test_stale(self):
        b = book()
        self.assertEqual(decide(b, fresh=False)[2], "stale")
        ref = enter(b, T+M)[0].position
        self.assertEqual(b.observe(ref, T+3*M, S, 110, False).status, c.Status.UNRESOLVED)
        self.assertFalse(b.mark_valid)
        self.assertFalse(decide(b, T+DAY, PE)[0].approved)
        with self.assertRaises(ValueError):
            b.observe(ref, T+2*DAY, S, 120, True)
        self.assertEqual(b.closed.equity, 100000)


class Integration(unittest.TestCase):
    def run_case(self, *, low=99, price=100, until=u.Z, evidence=u.E):
        fixture = u.Unified()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        s = fixture.study(low=low)
        r = s.run(u.F, evidence, u.V, {u.A: replace(u.Q, price=price)}, until)
        return s, r

    def test_double_touch_and_duplicate(self):
        s, r = self.run_case(low=89)
        self.assertEqual((r.net, s.state.equity, s.state.losses), (-4480, 95520, (1, 0)))
        with self.assertRaises(ValueError):
            s.run(u.F, u.E, u.V, {u.A: u.Q}, u.Z)
        self.assertEqual(s.book.closed.equity, 95520)

    def test_entry_gap(self):
        s, r = self.run_case(price=130)
        self.assertEqual(r.reason, "exit_pending")
        self.assertEqual(s.book.position.initial_risk, 16540)
        self.assertEqual(s.book.position.plan.risk, 4480)
        self.assertTrue(s.state.exit_pending)
        self.assertEqual(s.run(u.F, u.E, u.V, {}, u.Z).reason, "blocked")

    def test_stale(self):
        s, r = self.run_case(evidence=replace(u.E, fresh=False))
        self.assertEqual(r.reason, "stale")
        self.assertFalse(r.events)
        self.assertIsNone(s.book.pending)

    def test_cutoff_reconciliation(self):
        s, r = self.run_case(until=u.A)
        self.assertEqual(r.reason, "unresolved")
        self.assertTrue(s.state.unresolved)
        self.assertFalse(s.book.mark_valid)
        self.assertEqual(s.run(u.F, u.E, u.V, {}, u.Z).reason, "blocked")
        self.assertEqual(s.book.position.state.status, c.Status.UNRESOLVED)
