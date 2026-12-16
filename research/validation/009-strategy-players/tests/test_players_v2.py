import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta

from core.contracts import (IST, Action, ExecutionEvent, FeatureFrame, Instrument,
                            PositionRef, Reason, RiskDecision, Side)
from players import (Frame, Leg, OperatorX, Reading, State, golden_hour_window,
                     indicators_friend)

T = datetime(2026, 11, 10, 9, 30, tzinfo=IST)
M = timedelta(minutes=1)
CE, PE = Side.CE, Side.PE


class Players(unittest.TestCase):
    def test_causal(self):
        r = Reading("structure", 1, T, T, 5, "spot", "sign")
        for bad in (replace(r, available_at=T+M), replace(r, observed_at=T+M),
                    replace(r, observed_at=T-M), replace(r, value=float("nan"))):
            self.assertIsNone(indicators_friend(T, (bad,))["structure"])
        self.assertEqual(indicators_friend(T, (r,))["structure"], 1)

    def test_windows(self):
        for clock, expected in (("09:15","observe"), ("09:30","golden"), ("09:45","caution"),
                                ("11:30","golden"), ("12:00","caution"), ("13:00","golden"),
                                ("13:30","caution"), ("14:45","closed")):
            self.assertEqual(golden_hour_window(datetime.fromisoformat("2026-11-10T"+clock+"+05:30")), expected)


def meta(t, reason):
    return dict(schema_version=1, timestamp=t, available_at=t, source_hash="a"*64,
                candidate_hash="b"*64, reason_codes=(reason,))


def leg(t, side, price=100):
    inst = Instrument(date(2026,12,29), 25000, side, 50)
    q = FeatureFrame(inst, t, price, **meta(t, Reason.OBSERVED))
    sign = 1 if side == CE else -1
    start = T-15*M
    values = {k:(sign,"sign") for k in ("structure","pressure","regime","trend3",
                                        "premium","expansion","proxy_transition")}
    values.update(acceleration=(sign*.15,"ATR"), proxy_distance=(sign,"ATR"),
                  room=(2,"ATR"), move=(2,"ATR"), relative_volume=(1,"ratio"),
                  efficiency=(.55,"ratio"), rsi=(50,"index"))
    def reading(k, v, unit):
        end = start + ((t-start)//(3*M))*3*M if k == "trend3" else t
        return Reading(k, v, end, end, 5, "synthetic", unit)
    return Leg(q, tuple(reading(k,*v) for k,v in values.items()), 90, 150, inst,
               True, True, "accumulation" if side == CE else "distribution", 200, 700)


def frame(t,*legs):
    return Frame(t, "b"*64, "c"*64, legs, True)


def approve(p, signal, state):
    return RiskDecision(p.opportunity_id,p.instrument,True,50,**meta(p.timestamp,Reason.APPROVED))


op = OperatorX(approve)


def fill(s, price=100.5):
    r = s.reserved
    pos = PositionRef(r.proposal.opportunity_id, r.proposal.instrument, r.decision.quantity)
    return ExecutionEvent(pos,Action.ENTRY,s.at,price,**meta(s.at+M,Reason.PAPER_FILL))


def close(s, price=102):
    return ExecutionEvent(s.opened.position,Action.EXIT,s.opened.decision_at,price,
                          **meta(s.at+M,Reason.PAPER_FILL))


def opened(side=CE):
    s = op.step(frame(T,leg(T,side)), State()).state
    return op.confirm(fill(s),s)


def reversal():
    s = opened()
    for n in (2,3):
        t = T+n*M
        s = op.step(frame(t,replace(leg(t,CE),eligible=False),leg(t,PE)),s).state
    return s


class Coordination(unittest.TestCase):
    def test_both_books(self):
        for side in (CE,PE):
            f = frame(T,leg(T,side))
            r = op.step(f,State())
            self.assertEqual(r,op.step(f,State()))
            self.assertEqual(r.action,"propose")
            self.assertEqual(r.signals[0].score,100)
            self.assertTrue(r.signals[0].shooting)
            self.assertEqual(r.state.entries,(0,0))
            self.assertIsNone(r.state.opened)
            e = fill(r.state)
            s = op.confirm(e,r.state)
            self.assertEqual(sum(s.entries),1)
            self.assertEqual(op.confirm(e,s),s)
            self.assertEqual(op.step(frame(T+2*M,leg(T+2*M,side)),s).action,"hold")

    def test_vetoes(self):
        l = leg(T,CE)
        for bad in (replace(l,eligible=False),replace(l,route="failed_retest"),
                    replace(l,listing=None),replace(l,liquid=False),replace(l,net_expectancy=-1),
                    replace(l,tail_loss=None),replace(l,target=101),
                    replace(l,readings=tuple(x for x in l.readings if x.name!="premium")),
                    replace(l,readings=tuple(replace(x,value=5) if x.name=="move" else x
                                             for x in l.readings))):
            self.assertIsNone(op.step(frame(T,bad),State()).state.reserved)
        for s in (State(entries=(6,0)),State(losses=(2,0)),State(daily=-9800),
                  State(weekly=-15000),State(equity=5000)):
            self.assertIsNone(op.step(frame(T,l),s).state.reserved)
        self.assertEqual(OperatorX().step(frame(T,l),State()).reasons,("risk_missing",))
        def veto(p,*args):
            return RiskDecision(p.opportunity_id,p.instrument,False,0,**meta(T,Reason.BUDGET))
        self.assertEqual(OperatorX(veto).step(frame(T,l),State()).reasons,("BUDGET",))

    def test_full_transfer(self):
        s = reversal()
        self.assertTrue(s.exit_pending)
        self.assertEqual(s.switches,0)
        s = op.confirm(close(s),s)
        self.assertEqual(s.losses,(1,0))  # positive gross, negative net
        self.assertIsNone(s.intent)
        t = s.closed+14*M
        s = op.step(frame(t,leg(t,PE)),s).state
        self.assertIsNone(s.reserved)
        t += M
        s = op.step(frame(t,leg(t,PE)),s).state
        self.assertEqual(s.intent.expires_at,t+5*M)
        self.assertEqual(s.switches,0)
        event = fill(s)
        s = op.confirm(event,s)
        self.assertEqual(s.entries,(1,1))
        self.assertEqual(s.switches,1)
        self.assertIsNone(s.intent)
        self.assertEqual(op.confirm(event,s),s)

    def test_expiry_and_invalidation(self):
        s = reversal()
        s = op.confirm(close(s),s)
        for n in (20,29,30):
            t = s.closed+n*M
            r = op.step(frame(t,leg(t,PE)),s)
            self.assertIsNone(r.state.intent)
            self.assertEqual(bool(r.state.reserved),n==30)
        t = s.closed+15*M
        s = op.step(frame(t,leg(t,CE)),s).state
        self.assertIsNone(s.watch)
        self.assertIsNone(s.reserved)

    def test_conflict_and_unresolved(self):
        self.assertEqual(op.step(frame(T,leg(T,CE),leg(T,PE)),State()).reasons,("conflict",))
        s = op.step(frame(T+2*M,leg(T+2*M,PE)),opened()).state
        self.assertTrue(s.unresolved)
        self.assertIsNotNone(s.opened)
        self.assertEqual(op.step(frame(T+3*M,leg(T+3*M,PE)),s).action,"unresolved")

    def test_fill_identity_and_cancel(self):
        s = op.step(frame(T,leg(T,CE)),State()).state
        e = fill(s)
        with self.assertRaises(ValueError):
            op.confirm(replace(e,position=replace(e.position,quantity=100)),s)
        with self.assertRaises(ValueError):
            op.confirm(e,op.cancel(s,e.position.position_id))
        self.assertTrue(op.confirm(fill(s,200),s).exit_pending)
        self.assertEqual(op.step(frame(T+M,leg(T+M,CE)),s).action,"await_reconciliation")

    def test_bear_booking(self):
        for side, expected in ((CE,"tighten"),(PE,"exit")):
            t = T+2*M
            self.assertEqual(op.step(frame(t,leg(t,side,140)),opened(side)).action,expected)

    def test_last_executable_minute(self):
        t = T.replace(hour=14,minute=44)
        self.assertIn("no_fill_window",op.step(frame(t,leg(t,CE)),State()).reasons)
        s = reversal()
        s = op.confirm(close(s),s)
        t = s.closed+19*M
        self.assertIn("no_fill_window",op.step(frame(t,leg(t,PE)),s).reasons)

    def test_ordinary_and_rollover(self):
        s = opened()
        s = op.confirm(close(s),s)
        for n in (1,15,29,30):
            t = s.closed+n*M
            self.assertEqual(bool(op.step(frame(t,leg(t,PE)),s).state.reserved),n==30)
        t = T+timedelta(days=1)
        next_state = op.step(frame(t),s).state
        self.assertEqual(next_state.losses,(0,0))
        self.assertEqual(next_state.daily,0)
        self.assertEqual(next_state.weekly,-25)
        with self.assertRaises(ValueError):
            op.step(frame(t),opened())

    def test_invalid_temporal_input(self):
        with self.assertRaises(ValueError):
            op.step(frame(T,leg(T,CE)),State(at=T))
        for t in (T-M,T+M):
            self.assertEqual(op.step(frame(T,leg(t,CE)),State()).reasons,("data_quality",))
        with self.assertRaises(ValueError):
            op.step(frame(T,leg(T,CE),leg(T,CE)),State())
        with self.assertRaises(ValueError):
            op.step(frame(T,leg(T,CE)),State(candidate_hash="d"*64))

    def test_unknown_and_grouping(self):
        l = leg(T,CE)
        extra = Reading("ema9_21",1,T,T,21,"spot","sign")
        base = op.step(frame(T,l),State()).signals[0]
        enriched = replace(l,readings=l.readings+(extra,))
        self.assertEqual(op.step(frame(T,enriched),State()).signals[0].score,base.score)
        for side in (CE,PE):
            blank = replace(leg(T,side),readings=())
            signal = op.step(frame(T,blank),State()).signals[0]
            self.assertTrue(all(v is None for _,v in signal.groups))
            self.assertFalse(signal.shooting)
        late = replace(extra,name="trend5",observed_at=T-M)
        self.assertIsNone(indicators_friend(T,(late,))["trend5"])

    def test_persistence_and_cap(self):
        s = opened()
        for n in (2,4):
            t = T+n*M
            r = op.step(frame(t,replace(leg(t,CE),eligible=False),leg(t,PE)),s)
            self.assertEqual(r.action,"hold")
            s = r.state
        t += M
        r = op.step(frame(t,replace(leg(t,CE),eligible=False),leg(t,PE)),replace(s,switches=6))
        self.assertTrue(r.state.exit_pending)
        self.assertIsNone(r.state.transfer)

    def test_shadow_abstention_and_isolation(self):
        from players import Horizon
        f = frame(T,leg(T,CE))
        h = Horizon(5,T,T-timedelta(days=1),"e"*64,(.2,.7,.1),-5,(-10,-5,2),
                    22,.3,True,"break")
        r = op.step(replace(f,forecasts=(h,)),State())
        self.assertEqual(r.state.forecasts,(h,))
        self.assertEqual(r.decision,op.step(f,State()).decision)
        for bad in (replace(h,trained_through=T),replace(h,available_at=T+M),
                    replace(h,in_distribution=False),replace(h,probabilities=(1,1,0)),
                    replace(h,prior_sessions=1)):
            self.assertFalse(op.step(replace(f,forecasts=(bad,)),State()).state.forecasts)
