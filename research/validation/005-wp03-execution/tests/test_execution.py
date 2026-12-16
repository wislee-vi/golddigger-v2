"""SYNTHETIC ONLY. Arbitrary contracts, prices, capacities and hash placeholders."""
from dataclasses import replace
from datetime import datetime, date, timedelta
from decimal import Decimal
import unittest

from core.contracts import (IST, Action, Instrument, Opportunity, Reason,
                            RiskDecision, Side, Status)
from core.events import EventEnvelope
from execution import Candle, replay

T = datetime(2026, 1, 5, 10, 0, tzinfo=IST)
I = Instrument(date(2026, 1, 27), 22000, Side.CE, 50)
BASE = dict(timestamp=T, available_at=T, schema_version=1, candidate_hash="a"*64,
            source_hash="b"*64, opportunity_id="synthetic", instrument=I)
P = Opportunity(**BASE, reason_codes=(Reason.PROPOSED,), entry=99, stop=90, target=120)
R = RiskDecision(**BASE, reason_codes=(Reason.APPROVED,), approved=True, quantity=50)


def bar(n=1, **kw):
    return replace(Candle(I, T+timedelta(minutes=n), 100, 110, 95, 105,
                          200, 500, "c"*64), **kw)


class SyntheticReplay(unittest.TestCase):
    def test_costs_next_open_and_identity(self):
        bars = [bar(exit_after_close=True), bar(2, open=108, low=70)]
        result = replay(P, R, bars)
        self.assertEqual(result, replay(P, R, iter(bars)))
        buy, sell = result.events
        self.assertEqual((buy.available_at, sell.available_at), tuple(b.at for b in bars))
        self.assertEqual((buy.action, sell.action), (Action.ENTRY, Action.EXIT))
        self.assertEqual((buy.price, sell.price), (100.5, 107.46))
        self.assertEqual((result.gross, result.fees, result.net), (348, 100, 248))
        self.assertTrue(result.valid)
        for n, e in enumerate(result.events + result.states, 1):
            e.check_position(buy.position)
            env = EventEnvelope(n, e)
            self.assertEqual(env, EventEnvelope.from_json(env.to_json()))

    def test_slippage_stress(self):
        self.assertEqual([replay(P,R,[bar(high=121)],slip_bps=b).net
                          for b in (25,50,100,250)], list(map(Decimal, ["872.5","845","790","625"])))

    def test_gap_and_known_open_precedence(self):
        r = replay(P,R,[bar(),bar(2,open=80,low=75,high=130)])
        self.assertEqual((r.reason,r.events[-1].price,r.ambiguous), ("gap_stop",79.6,False))
        r = replay(P,R,[bar(),bar(2,open=125,high=130,low=75)])
        self.assertEqual((r.reason,r.ambiguous), ("target",False))

    def test_ambiguous_entry_bar(self):
        bars = [bar(low=90, high=120)]
        for stress, price in ((False,89.55),(True,119.4)):
            r = replay(P,R,bars,target_first_stress=stress)
            self.assertTrue(r.ambiguous)
            self.assertEqual(r.events[-1].price, price)

    def test_prospective(self):
        r = replay(P,R,[bar(next_stop=99),bar(2)])
        self.assertEqual(r.events[-1].available_at, bar(3).at)
        self.assertEqual(r.events[-1].price,98.505)
        with self.assertRaises(ValueError):
            replay(P,R,[bar(next_stop=89)])

    def test_breached_update_even_on_recovery(self):
        r = replay(P,R,[bar(next_stop=106),bar(2,open=109)])
        self.assertEqual(r.states[-2].status,Status.EXIT_PENDING)
        self.assertEqual((r.reason,r.events[-1].price),("breached_update",108.455))

    def test_missing_and_stale(self):
        for bad in (None, bar(0), bar(3), bar(1,open_units=0)):
            self.assertFalse(replay(P,R,[bad,bar()]).events)
        for bad in (None,bar(),bar(3),bar(2,open_units=0)):
            r = replay(P,R,[bar(exit_after_close=True),bad,bar(2)])
            self.assertFalse(r.valid)
            self.assertTrue(r.blocks_entry)
            self.assertIsNone(r.net)
            self.assertEqual(len(r.events),1)
            self.assertEqual(r.states[-1].status,Status.UNRESOLVED)

    def test_exact_identity(self):
        for change in (dict(side=Side.PE),dict(expiry=date(2026,2,24)),
                       dict(strike=22100),dict(lot_size=25)):
            other = replace(I,**change)
            self.assertFalse(replay(P,R,[bar(instrument=other)]).events)
            self.assertFalse(replay(P,R,[bar(),bar(2,instrument=other)]).valid)

    def test_veto_and_mismatch(self):
        veto = replace(R,approved=False,quantity=0,reason_codes=(Reason.BUDGET,))
        self.assertEqual(replay(P,veto,[]).reason,"veto")
        with self.assertRaises(ValueError):
            replay(P,replace(R,opportunity_id="different"),[])
        with self.assertRaises(ValueError):
            replace(R,quantity=51)

    def test_bad_data(self):
        for change in (dict(low=101),dict(open=float("nan")),dict(volume=-1),
                       dict(at=T.replace(tzinfo=None))):
            with self.assertRaises(ValueError):
                bar(**change)

    def test_session_end(self):
        late = T.replace(hour=15,minute=28)
        r = replay(P,replace(R,timestamp=late),[bar(at=late+timedelta(minutes=1))])
        self.assertEqual(r.reason,"unresolved_outside_session")
        self.assertIsNone(r.net)

    def test_liquidity(self):
        r = replay(P,R,[bar(open_units=50,volume=50,low=80)])
        self.assertFalse(r.valid)
        self.assertEqual(r.fees,50)

    def test_empty_held_minute(self):
        r = replay(P,R,[bar(),bar(2,open_units=0,volume=0),bar(3,high=130)])
        self.assertEqual(r.reason,"unresolved_no_trades")
        self.assertTrue(r.blocks_entry)

    def test_prior_stop_wins_before_update(self):
        r = replay(P,R,[bar(low=89,next_stop=103)])
        self.assertEqual(r.events[-1].price,89.55)
        self.assertEqual(r.states[-1].stop,90)

    def test_pe_and_no_read_past_exit(self):
        pe = replace(I,side=Side.PE)
        def stream():
            yield bar(instrument=pe,low=85)
            self.fail("consumed future candle")
        r = replay(replace(P,instrument=pe),replace(R,instrument=pe),stream())
        self.assertEqual(r.reason,"stop")
        self.assertEqual(r.events[-1].position.instrument,pe)
