import unittest
from datetime import date, datetime, timedelta, timezone
from dataclasses import replace
from fractions import Fraction as F

from core.contracts import (Opportunity, Side, Instrument, Reason, ExecutionEvent,
                            Action, PositionRef, Status, HandoverIntent)
from risk import LittleRat, Costs, Evidence
from risk.risk import band

C, S = "a"*64, "b"*64
T = datetime(2026, 3, 2, 4, tzinfo=timezone.utc)
CE = Instrument(date(2026, 4, 28), 25000, Side.CE, 50)
PE = replace(CE, side=Side.PE)
M = timedelta(minutes=1)


def meta(t, reason):
    return dict(timestamp=t, available_at=t, candidate_hash=C, source_hash=S,
                schema_version=1, reason_codes=(reason,))


def book(name="baseline", slip=.005):
    return LittleRat(name, C, Costs(slip, 100))


def proposal(t=T, i=CE, **kwargs):
    o = Opportunity(**meta(t, Reason.PROPOSED), opportunity_id=str(t.timestamp()),
                    instrument=i, entry=100, stop=90, target=150)
    return replace(o, **kwargs)


def evidence(i=CE, **kwargs):
    return replace(Evidence(i, True, True, "golden", "trend", 95, False, "trend"), **kwargs)


def fill(o, q, t, action, px):
    return ExecutionEvent(**meta(t, Reason.PAPER_FILL), action=action, decision_at=o.timestamp,
                          position=PositionRef(o.opportunity_id, o.instrument, q), price=px)


def enter(b, t=T, i=CE, px=100.5):
    o = proposal(t, i)
    decision, plan, why = b.decide(o, evidence(i), S)
    assert decision.approved, why
    state = b.fill(fill(o, decision.quantity, t+M, Action.ENTRY, px))
    return o, state, plan


def trade(b, t=T, i=CE, px=100.6):
    o, state, plan = enter(b, t, i)
    return b.fill(fill(o, plan.quantity, t+2*M, Action.EXIT, px))


class Synthetic(unittest.TestCase):
    def test_profiles(self):
        for name, q in zip(("baseline","conservative","balanced","aggressive"), (400,50,150,300)):
            d, p, _ = book(name).decide(proposal(), evidence(), S)
            d.check_opportunity(proposal())
            self.assertEqual(d.quantity, q)
            self.assertEqual(p.risk, F("10.95")*q+100)
            self.assertEqual(p.reward, F("48.75")*q-100)
            self.assertEqual(p.breakeven, (F("100.5")+F(100,q))/F(".995"))
            self.assertGreater(p.net_rr, 2)

    def test_invalid(self):
        for e in (None, evidence(PE), evidence(valid=None), evidence(fresh=False),
                  evidence(score=float("nan")), evidence(session=None), evidence(strategy=""),
                  evidence(regime=None), evidence(exceptional_verified=None)):
            self.assertFalse(book().decide(proposal(), e, S)[0].approved)
        for args in ((None,100), (.005,-1), (float("nan"),100), (1,0)):
            with self.assertRaises(ValueError):
                Costs(*args)
        with self.assertRaises(ValueError):
            book("unknown")

    def test_cash_lots_and_expiry(self):
        for i in (replace(CE, lot_size=500), replace(CE, expiry=date(2026,6,30))):
            self.assertFalse(book().decide(proposal(i=i), evidence(i), S)[0].approved)
        o = proposal(entry=2000, stop=1999, target=2200)
        self.assertFalse(book().decide(o, evidence(), S)[0].approved)
        o = proposal(entry=1000, stop=999, target=1200)
        self.assertEqual(book().decide(o, evidence(), S)[0].quantity, 50)

    def test_dynamic(self):
        for verified, score, cap in [(True,90,3500),(False,95,2000),(True,89,2000)]:
            p = book("balanced").decide(proposal(), evidence(score=score, exceptional_verified=verified), S)[1]
            self.assertEqual(p.allowance, cap)
        self.assertFalse(book("balanced").decide(proposal(), evidence(score=74), S)[0].approved)
        e = evidence(PE, session="caution", regime="range")
        self.assertEqual(book().decide(proposal(i=PE), e, S)[1].allowance, F(5000*9,32))

    def test_rr_and_stress(self):
        o = proposal(target=121)
        self.assertFalse(book().decide(o, evidence(), S)[0].approved)
        self.assertTrue(book("aggressive").decide(o, evidence(), S)[0].approved)
        self.assertEqual([book(slip=s).decide(proposal(), evidence(), S)[0].quantity
                          for s in (.0025,.005,.01,.025)], [450,400,400,300])

    def test_reservation_identity_and_replay(self):
        b = book()
        o = proposal()
        d = b.decide(o,evidence(),S)[0]
        self.assertFalse(b.decide(proposal(T+M),evidence(),S)[0].approved)
        with self.assertRaises(ValueError):
            b.fill(fill(o,d.quantity-50,T+2*M,Action.ENTRY,100))
        b.cancel(o.opportunity_id)
        self.assertFalse(b.decide(proposal(T+M),evidence(),S)[0].approved)

    def test_mark_trail_and_close(self):
        b = book()
        o, s, p = enter(b)
        ref = s.position
        self.assertFalse(b.decide(proposal(T+M,PE),evidence(PE),S)[0].approved)
        b.observe(ref,T+2*M,S,120,True,105)
        with self.assertRaises(ValueError):
            b.observe(ref,T+3*M,S,110,True,104)
        state = b.observe(ref,T+3*M,S,110,True,111)
        self.assertEqual(state.status, Status.EXIT_PENDING)
        self.assertGreater(b.marked.drawdown, b.closed.drawdown)
        self.assertEqual(b.observe(ref,T+4*M,S,115,True).status, Status.EXIT_PENDING)
        event = fill(o,p.quantity,T+5*M,Action.EXIT,89.55)
        state, net, r = b.fill(event)
        self.assertEqual((state.status,net,r), (Status.CLOSED,-p.risk,-1))
        self.assertGreater(b.marked.worst,b.closed.worst)
        with self.assertRaises(ValueError):
            b.fill(event)

    def test_gap_and_unresolved(self):
        b = book()
        o,s,p = enter(b,px=110)
        self.assertEqual(s.status,Status.EXIT_PENDING)
        self.assertEqual(b.observe(s.position,T+2*M,S,None,False).status, Status.UNRESOLVED)
        self.assertFalse(b.mark_valid)
        self.assertFalse(b.decide(proposal(T+60*M),evidence(),S)[0].approved)

    def test_loss_win_loss_and_reset(self):
        b = book()
        for n, px in enumerate([100.6,110,100.6]):
            trade(b,T+n*40*M,px=px)
        self.assertEqual(b.losses[T.date(),Side.CE],2)
        self.assertEqual(b.streak[T.date(),"trend"],1)
        self.assertEqual(b.decide(proposal(T+120*M),evidence(),S)[2],"side_cap")
        self.assertTrue(b.decide(proposal(T+1440*M),evidence(),S)[0].approved)

    def test_streak(self):
        b = book()
        trade(b)
        trade(b,T+40*M,PE)
        o,s,p = enter(b,T+80*M)
        self.assertEqual(p.allowance,2500)
        b.fill(fill(o,p.quantity,T+82*M,Action.EXIT,100.6))
        self.assertFalse(b.decide(proposal(T+120*M,PE),evidence(PE),S)[0].approved)

    def test_clocks(self):
        for switch, minutes in [(False,30),(True,15)]:
            b = book()
            trade(b)
            t = T+(2+minutes)*M
            intent = HandoverIntent(**meta(t-2*M,Reason.HANDOVER),position=b.last_exit.position,
                                    target=PE,expires_at=t+M) if switch else None
            self.assertEqual(b.decide(proposal(t-M,PE),evidence(PE),S,intent)[2],"cooldown")
            self.assertTrue(b.decide(proposal(t,PE),evidence(PE),S,intent)[0].approved)

    def test_drawdown(self):
        self.assertEqual([band(F(n,100)) for n in range(1,6)], [1,.75,.5,.25,0])
        for name in ("baseline","aggressive"):
            b = book(name)
            trade(b,px=80)
            self.assertGreater(b.closed.drawdown,.05)
            self.assertEqual(b.decide(proposal(T+1440*M),evidence(),S)[0].approved,name=="baseline")

    def test_budget_and_week(self):
        b = book()
        trade(b,px=75)
        self.assertFalse(b.decide(proposal(T+40*M),evidence(),S)[0].approved)
        t = T+1440*M
        o,s,p = enter(b,t)
        self.assertEqual(p.allowance,4700)
        b.fill(fill(o,p.quantity,t+2*M,Action.EXIT,75))
        self.assertFalse(b.decide(proposal(t+1440*M),evidence(),S)[0].approved)
        self.assertTrue(b.decide(proposal(T+7*1440*M),evidence(),S)[0].approved)

    def test_entry_cap_and_opposite_side(self):
        b = book()
        for n in range(6):
            trade(b,T+40*n*M,px=101)
        t = T+240*M
        self.assertEqual(b.decide(proposal(t),evidence(),S)[2],"side_cap")
        self.assertTrue(b.decide(proposal(t+M,PE),evidence(PE),S)[0].approved)

    def test_peak_room(self):
        b = book("aggressive")
        trade(b,px=86)
        self.assertEqual(b.closed.equity,95550)
        # At 4.45% the band permits 875 but remaining peak room is only 550.
        self.assertFalse(b.decide(proposal(T+40*M),evidence(),S)[0].approved)

    def test_cash_after_gap(self):
        o = proposal(T+1440*M,entry=1900,stop=1899,target=2020)
        self.assertTrue(book().decide(o,evidence(),S)[0].approved)
        b = book()
        trade(b,px=85)
        self.assertFalse(b.decide(o,evidence(),S)[0].approved)

    def test_exact_budget_and_net_zero(self):
        b = book(slip=0)
        i = replace(CE,lot_size=10)
        o = proposal(i=i)
        d,p,_ = b.decide(o,evidence(i),S)
        self.assertEqual((p.quantity,p.risk),(490,5000))
        b = book()
        trade(b,px=100.75)
        self.assertEqual(b.losses[T.date(),Side.CE],0)
        self.assertEqual(b.closed.equity,100000)
