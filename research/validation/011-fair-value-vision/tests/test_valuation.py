"""Synthetic fixtures only."""
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from valuation.timeframes import Candle, features
from valuation.fair_value import Contract, Snapshot, estimate
from valuation.scenarios import Path, evaluate

T = datetime(2025, 1, 6, 10, tzinfo=timezone.utc)
M = timedelta(minutes=1)
C = Contract("test", "CE", 100, T + timedelta(days=30), 10)
S = Snapshot(C, T, T, 100, 1.9, 2, 20, .04, .01, .18, .22,
             "independent peers", True, .1, 30, .05)


class Timing(unittest.TestCase):
    def test_closed_only(self):
        rows = [Candle(T-i*M, T-i*M, 100-i) for i in range(5)]
        windows = {"3m": [(T-5*M, T-2*M), (T-2*M, T+M)]}
        result = features(T, rows, windows)
        self.assertEqual(result["3m"]["close"], 98)
        self.assertTrue(result["3m"]["partial"])
        self.assertEqual(result, features(T, rows+[Candle(T+M,T+M,999)], windows))
        for bad in (rows[:-1], rows+[rows[-1]],
                    rows[:-1]+[replace(rows[-1], available=T+M)],
                    rows[:-1]+[replace(rows[-1], closed=False)]):
            self.assertTrue(features(T,bad,windows)["3m"]["abstain"])

    def test_future_inputs(self):
        self.assertTrue(estimate(T, replace(S, available=T+M))["abstain"])
        self.assertTrue(estimate(T, replace(S, observed=T+M))["abstain"])


class Pricing(unittest.TestCase):
    def test_band(self):
        r = estimate(T,S)
        self.assertEqual(r["reason"], "under")
        self.assertTrue(2.4 < r["theoretical"] < 2.5)
        self.assertLess(r["sensitivity"]["time_decay"],0)
        self.assertGreater(r["sensitivity"]["iv_up_1_point"],0)
        self.assertGreater(r["sensitivity"]["spot_up_1pct"],0)
        put = estimate(T,replace(S,contract=replace(C,side="PE")))
        self.assertLess(put["sensitivity"]["spot_up_1pct"],0)
        self.assertTrue(estimate(T,replace(S,roundtrip_cost=.5))["abstain"])
        self.assertEqual(estimate(T,replace(S,bid=4,ask=4.1))["reason"],"over")

    def test_invalid(self):
        for changes in (dict(iv_low=None),dict(iv_high=float("nan")),dict(depth=0),
                        dict(verified_ex_quote=False),dict(bid=3),dict(error_bound=0),
                        dict(calibration_sessions=1),dict(observed=T-2*M),
                        dict(spot=200),dict(contract=replace(C,expiry=T))):
            with self.subTest(changes=changes):
                self.assertTrue(estimate(T,replace(S,**changes))["abstain"])


class Scenarios(unittest.TestCase):
    def setUp(self):
        self.paths = [Path(C,T-i*1440*M,T-i*1440*M+M,.01,
                          ((.95,1.6,1.4),),"a") for i in range(1,21)]

    def run_case(self,paths,allowed=True,s=S):
        return evaluate(T,s,paths,horizon=1,regime="a",target=3,stop=1.7,
                        risk_allowed=allowed)

    def test_joint(self):
        self.paths[0] = replace(self.paths[0],bids=((.5,1,.7),))
        self.paths[1] = replace(self.paths[1],bids=((.9,1.2,1),))
        r = self.run_case(self.paths)
        self.assertFalse(r["abstain"])
        self.assertEqual(r["probabilities"]["target"],.9)
        self.assertAlmostEqual(r["underlying_mean_return"],.01)
        self.assertAlmostEqual(r["expected_pnl"],8)
        self.assertAlmostEqual(r["cvar95"],10.5)
        self.assertEqual(r["downside"],.1)
        self.assertEqual(r,self.run_case(list(reversed(self.paths))))
        self.assertTrue(self.run_case(self.paths,False)["abstain"])
        self.assertTrue(self.run_case(self.paths,s=replace(S,roundtrip_cost=1))["abstain"])

    def test_availability(self):
        r = self.run_case(self.paths)
        future = replace(self.paths[0],available=T+M,bids=())
        self.assertEqual(r,self.run_case(self.paths+[future]))
        for bad in (future,replace(future,available=T),replace(self.paths[0],contract=replace(C,strike=99)),
                    replace(self.paths[0],bids=((.5,2,1),)),self.paths[1]):
            self.assertTrue(self.run_case([bad]+self.paths[1:])["abstain"])

    def test_calendar(self):
        from valuation.timeframes import schedule
        windows = schedule([(T-5*M,T),(T+1440*M,T+1445*M)])
        rows = [Candle(T-i*M,T-i*M,10+i) for i in range(5)]
        result = features(T,rows,windows)
        self.assertTrue(result["weekly"]["partial"])
        self.assertTrue(result["weekly"]["abstain"])
        self.assertEqual(result["daily"]["relative_equilibrium"],(10,12,14))
        self.assertTrue(result["3m"]["partial"])
        self.assertEqual(result["3m"]["end"],T-2*M)

    def test_first_touch(self):
        hit = (.95,1.6,1.4)
        gap = (.5,1,.7)
        paths = [replace(p,bids=(gap,hit),available=p.start+2*M) for p in self.paths]
        r = evaluate(T,S,paths,horizon=2,regime="a",target=3,stop=1.7,risk_allowed=True)
        self.assertEqual(r["probabilities"]["stop"],1)
        self.assertLess(r["expected_R"],-1)
        self.assertTrue(r["abstain"])

    def test_uncertain_mean(self):
        paths = [replace(p,bids=((.5,1,.7),)) for p in self.paths[:9]]+self.paths[9:]
        r = self.run_case(paths)
        self.assertGreater(r["expected_pnl"],0)
        self.assertLessEqual(r["bootstrap_lower_pnl"],0)
        self.assertTrue(r["abstain"])
