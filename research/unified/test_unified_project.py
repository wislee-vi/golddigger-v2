import unittest
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from test_execution import P,R,bar,I,Side
from unified_project import worst_case,evidence_report,verified
class WorstCase(unittest.TestCase):
 def test_double_touch_both_long_option_sides(self):
    for side in (Side.CE,Side.PE):
        i=replace(I,side=side)
        x=worst_case(replace(P,instrument=i),replace(R,instrument=i),
                     [bar(instrument=i,low=80,high=130)])
        self.assertEqual((x.reason,x.ambiguous,x.stress_exit_reference),("stop",True,D("80")))
        self.assertLess(x.stress_net_estimate,x.candle_net_estimate)
        self.assertFalse(x.executable_fill)
 def test_gap_loss_worse_than_stop_and_gap_open(self):
    x=worst_case(P,R,[bar(),bar(2,open=80,low=72,high=130)])
    self.assertEqual((x.reason,x.stress_exit_reference),("gap_stop",D("72")))
    self.assertLess(x.stress_net_estimate,x.candle_net_estimate)
 def test_open_already_at_target_is_known_order(self):
    x=worst_case(P,R,[bar(),bar(2,open=125,low=70,high=130)])
    self.assertEqual(x.reason,"target")
    self.assertEqual(x.stress_net_estimate,x.candle_net_estimate)
 def test_missing_and_wrong_contract_do_not_fake_exit(self):
    for next_bar in ([],[bar(3)],[bar(2,instrument=replace(I,lot_size=25))]):
        x=worst_case(P,R,[bar(),*next_bar])
        self.assertTrue(x.blocks_entry)
        self.assertIsNone(x.stress_net_estimate)
 def test_no_depth_capacity_no_estimated_fill(self):
    x=worst_case(P,R,[bar(open_units=0,low=80,high=130)])
    self.assertTrue(x.reason.startswith("abstain"))
    self.assertIsNone(x.stress_net_estimate)
 def test_no_future_candle_read(self):
    def stream():
      yield bar(low=80,high=130)
      self.fail("peeked after exit")
    self.assertTrue(worst_case(P,R,stream()).ambiguous)
 def test_slippage_and_fees_worsen_estimate(self):
    c=[bar(low=80,high=130)]
    mild=worst_case(P,R,c,slip_bps=25,round_trip_fee=100)
    rough=worst_case(P,R,c,slip_bps=200,round_trip_fee=200)
    self.assertLess(rough.stress_net_estimate,mild.stress_net_estimate)
 def test_sources_in_one_report_never_mix_tiers(self):
    r=evidence_report()
    self.assertEqual(r["sources"]["claude_reference"]["tier"],"synthetic_fixture")
    self.assertEqual(r["sources"]["option_candles"]["count"],146280)
    self.assertEqual(r["sources"]["index_candles"]["count"],25945)
    self.assertTrue(all(not row["training_eligible"] and not row["executable_quote_evidence"]
                        for row in r["sources"].values()))
 def test_hash_mismatch_fails_closed(self):
    with TemporaryDirectory() as td:
      p=Path(td)/"x";p.write_bytes(b"fixture")
      with self.assertRaises(ValueError):verified(p,"f"*64)

