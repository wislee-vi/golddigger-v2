import unittest
from receipt_evidence import receipt_check,outcome_join
I=dict(provider="Dhan",segment="NSE_FNO",security_id="sample_exact",expiry="2026-12-29",strike=26000,side="CE",lot=65)
M=dict(I,session="2026-12-16",sha256="a"*64,received_at="2026-12-16T03:44:00Z")
Q=dict(I,packet_kind="depth",depth_received_at="2026-12-16T03:45:00Z",connection_generation="c2",
       master_sha256="a"*64,bid=99,ask=100,bid_size=65,ask_size=130)
D=dict(I,at="2026-12-16T03:45:01Z",connected_at="2026-12-16T03:44:50Z",connection_generation="c2",action="buy",units=130,decision_id="a1")
O=dict(I,decision_id="a1",ended_at="2026-12-16T03:46:00Z",available_at="2026-12-16T03:46:02Z",complete_exact_contract_path=True)
class Receipt(unittest.TestCase):
 def test_fresh_record_is_only_receipt_evidence(self):
    self.assertEqual(receipt_check(M,Q,D),"receipt_only_research")
 def test_never_substitute_publication(self):
    self.assertEqual(receipt_check(M,dict(Q,published_at=Q["depth_received_at"]),D),"separate_source_time_review_required")
 def test_reconnect_invalidates_depth(self):
    self.assertEqual(receipt_check(M,Q,dict(D,connection_generation="c3")),"stale_connection")
    self.assertEqual(receipt_check(M,Q,dict(D,connected_at=D["at"])),"invalid_clock")
 def test_future_stale_or_non_depth_rejected(self):
    self.assertEqual(receipt_check(M,dict(Q,depth_received_at="2026-12-16T03:45:02Z"),D),"invalid_clock")
    self.assertEqual(receipt_check(M,Q,dict(D,at="2026-12-16T03:45:04Z")),"stale_depth")
    self.assertEqual(receipt_check(M,dict(Q,packet_kind="ltp"),D),"not_depth")
 def test_size_uses_correct_side_and_lot(self):
    self.assertEqual(receipt_check(M,Q,dict(D,action="sell")),"insufficient_side_size")
    self.assertEqual(receipt_check(M,Q,dict(D,units=66)),"invalid_units")
 def test_bad_identity_and_master(self):
    self.assertEqual(receipt_check(M,dict(Q,security_id="other"),D),"identity_mismatch")
    self.assertEqual(receipt_check(M,dict(Q,master_sha256="b"*64),D),"master_mismatch")
 def test_outcomes_bound_to_decision_exact_contract_and_maturity(self):
    self.assertEqual(outcome_join(D,dict(O,decision_id="b1"),O["available_at"]),"unmatched_outcome")
    self.assertEqual(outcome_join(D,dict(O,side="PE"),O["available_at"]),"unmatched_outcome")
    self.assertEqual(outcome_join(D,O,O["ended_at"]),"unmatured_outcome")
    self.assertEqual(outcome_join(D,dict(O,complete_exact_contract_path=False),O["available_at"]),"unresolved_quote_gap")
    self.assertEqual(outcome_join(D,O,O["available_at"]),"research_join_only")

