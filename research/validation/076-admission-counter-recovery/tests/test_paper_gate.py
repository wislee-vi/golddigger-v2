import json, sqlite3, tempfile, unittest
from datetime import datetime
from pathlib import Path
from paper_gate import process, evaluate, publish

D=datetime.fromisoformat("2026-12-16T11:35:10+05:30")
A={"decision_id":"a"*20,"type":"ENTRY","action":"BUY","side":"CE","label":"redact me","context":{"ltp":73}}
def sample(**kw):
    return dict({"at":D.isoformat(),"mode":"SHADOW_READ_ONLY","market_open":True,"entry_window":True,"decisions":[A]}, **kw)
class PaperGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def run_gate(self,r=sample(),now=D,db=None):
        src=self.path/"source"
        src.write_text(json.dumps(r))
        return process(src, db or self.path/"audit", now)
    def test_no_fill_without_evidence(self):
        r=self.run_gate()
        self.assertEqual(r["state"],"candidate_blocked")
        self.assertEqual(r["current_candidates"],1)
        self.assertEqual(r["scored_fills"],0)
        self.assertIsNone(r["pnl"])
        self.assertFalse(r["paper_fill_authority"])
        self.assertFalse(r["real_order_authority"])
    def test_asserted_depth_not_trusted(self):
        a=dict(A,contract=dict(provider="Dhan",segment="NSE_FNO",security_id="1",expiry="1",strike=1,side="CE",lot=1),published_at=D.isoformat())
        self.assertEqual(self.run_gate(sample(decisions=[a]))["state"],"candidate_blocked")
        self.assertEqual(evaluate(sample(decisions=[a]),D)[2][0]["gates"][0],"dated_master_unverified")
    def test_stale_future_and_previous_session(self):
        for at in ("2026-12-16T11:34:09+05:30","2026-12-16T11:35:11+05:30","2026-12-15T11:35:10+05:30"):
            self.assertEqual(self.run_gate(sample(at=at))["state"],"waiting_for_fresh_source")
    def test_cutoff(self):
        d=D.replace(hour=14,minute=45)
        self.assertEqual(self.run_gate(sample(at=d.isoformat()),d)["state"],"entry_cutoff")
    def test_closed(self):
        self.assertEqual(self.run_gate(sample(market_open=False))["state"],"outside_paper_session")
    def test_duplicate_id_rejected(self):
        self.assertEqual(self.run_gate(sample(decisions=[A,A]))["state"],"invalid_shadow_source")
    def test_untrusted_input_rejected(self):
        for r in (sample(mode="PAPER"), sample(decisions={}), sample(at="2026-12-16T11:35:10")):
            self.assertEqual(self.run_gate(r)["state"],"invalid_shadow_source")
    def test_restart_reconcile_and_dedupe(self):
        a,b=self.run_gate(),self.run_gate(sample(at=D.replace(second=30).isoformat()),D.replace(second=30))
        self.assertEqual(a["audited_cycles_today"],b["audited_cycles_today"])
        self.assertEqual(b["blocked_candidate_observations_today"],1)
        with sqlite3.connect(self.path/"audit") as db:
            with self.assertRaises(sqlite3.IntegrityError): db.execute("DELETE FROM minutes")
    def test_audit_unavailable(self):
        self.assertEqual(self.run_gate(db=self.path/"missing"/"db")["state"],"waiting_for_audit_reconciliation")
    def test_redaction(self):
        r=self.run_gate()
        publish(self.path/"status",r)
        s=(self.path/"status").read_text()
        for value in ("redact me","73","a"*20):
            self.assertNotIn(value,s)
if __name__=="__main__":unittest.main()
