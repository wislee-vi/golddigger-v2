"""Synthetic policy controls, loaded against disposable candidate copies."""
import unittest
from dataclasses import replace
import test_players_v2 as player
import test_selective as baseline
from core import contracts as c
from risk_stress.study import CE, PE, M, T, PROFILES, book, decide, enter, meta, trade


class Revision(unittest.TestCase):
    def test_qualification(self):
        for side in ("CE", "PE"):
            t = baseline.Test()
            t.setUp()
            sign = t.select_side(side)
            t.ctx["vwap_dist_atr15"] = 2 * sign
            rows = [dict(date=baseline.DAY, side=side, status="closed", id=i,
                         setup="Reverse Star") for i in range(20)]
            for count in (6, 7, 20):
                for prior in (None, 255):
                    self.assertEqual(t.q(prior, rows[:count]), baseline.PASS)
            t.ctx["hunter"][side]["strategy"] = "Reverse Star"
            self.assertEqual(t.q(books=rows[:5]), baseline.PASS)
            self.assertEqual(t.q(books=rows[:6]), (False, ["reverse_star_daily_cap"]))

    def test_real_fills_and_exposure(self):
        for profile in PROFILES:
            for leg, other in ((CE, PE), (PE, CE)):
                with self.subTest(profile=profile, side=leg.side):
                    b = book(profile)
                    for n in range(8):
                        plan, net, _ = trade(b, T+32*n*M, leg, price=110)
                        self.assertGreater(net, 0)
                        self.assertLessEqual(plan.risk, plan.allowance)
                    self.assertEqual(b.entries[T.date(), leg.side], 8)
                    at = T+256*M
                    self.assertEqual(decide(b, at-M, leg)[2], "cooldown")
                    enter(b, at, leg)
                    self.assertEqual(decide(b, at+2*M, other)[2], "exposure_or_duplicate")

    def test_net_losses_and_independence(self):
        for leg, other in ((CE, PE), (PE, CE)):
            b = book()
            for n, px in enumerate([110]*5+[100.6, 110, 100.6]):
                _, net, _ = trade(b, T+32*n*M, leg, price=px)
                self.assertEqual(net < 0, px == 100.6)
            self.assertEqual(b.losses[T.date(), leg.side], 2)
            self.assertEqual(decide(b, T+256*M, leg)[2], "side_cap")
            self.assertEqual(decide(b, T+257*M, other)[2], "approved")

    def test_remaining_room(self):
        for leg in (CE, PE):
            for period, key in (("daily", T.date()), ("weekly", T.date().isocalendar()[:2])):
                b = book()
                b.entries[T.date(), leg.side] = 30
                ledger = getattr(b, period)
                ledger[key] = -b.profile[period+"_loss_budget"]
                self.assertEqual(decide(b, T, leg)[2], "policy_or_size")
                ledger[key] += 1000
                decision, plan, _ = decide(b, T+M, leg)
                self.assertTrue(decision.approved)
                self.assertLessEqual(plan.risk, 1000)

    def test_switch_gate(self):
        for source, target in ((CE, PE), (PE, CE)):
            b = book()
            trade(b, T, source, price=110)
            b.entries[T.date(), target.side] = 8
            at = b.last_exit.timestamp+15*M
            intent = c.HandoverIntent(**meta(at-2*M, c.Reason.HANDOVER),
                                      position=b.last_exit.position, target=target, expires_at=at+3*M)
            self.assertEqual(decide(b, at-M, target, intent=intent)[2], "cooldown")
            b.handovers[T.date()] = 6
            self.assertEqual(decide(b, at, target, intent=intent)[2], "invalid_handover")
            b.handovers[T.date()] = 5
            self.assertEqual(decide(b, at+M, target, intent=intent)[2], "approved")

    def test_coordinator(self):
        p = player
        for side in (p.CE, p.PE):
            leg = p.leg(p.T, side)
            for count in (6, 15):
                state = p.State(entries=(count, count))
                def step(l, s=state):
                    return p.op.step(p.frame(p.T, l), s)
                self.assertIsNotNone(step(leg).state.reserved)
                self.assertEqual(step(replace(leg, eligible=False)).reasons, ("no_setup",))
                self.assertEqual(step(leg, replace(state, losses=(2, 2))).reasons, ("cap",))

    def test_confirmed_transfer(self):
        p = player
        s = p.reversal()
        s = replace(p.op.confirm(p.close(s), s), entries=(1, 6))
        t = s.closed+15*M
        def attempt(eligible):
            leg = replace(p.leg(t, p.PE), eligible=eligible)
            return p.op.step(p.frame(t, leg), s).state
        self.assertIsNone(attempt(False).reserved)
        ready = attempt(True)
        self.assertIsNotNone(ready.intent)
        done = p.op.confirm(p.fill(ready), ready)
        self.assertEqual((done.entries, done.switches), ((1, 7), 1))

    def test_unified_seventh(self):
        import test_unified as u
        fixture = u.Unified()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        session = fixture.study()
        session.state = replace(session.state, entries=(6, 0))
        session.book.entries[u.T.date(), u.I.side] = 6
        result = session.run(u.F, u.E, u.V, {u.A: u.Q}, u.Z)
        self.assertEqual(result.reason, "target")
        self.assertEqual(session.state.entries, (7, 0))
        self.assertEqual(session.book.entries[u.T.date(), u.I.side], 7)
