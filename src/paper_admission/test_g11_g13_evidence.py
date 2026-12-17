"""G11 (backup/restore, rollback, kill-switch-safe) and G13 (advisory independence) fixture evidence.

Synthetic fixtures only: proves component behaviour, not production readiness. It does NOT
by itself close G11 or G13 (those need full-system recovery and parity runs on the authorized host).
"""
import ast, json, shutil, sqlite3, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
from paper_gate import process, write_audit

SRC = Path(__file__).resolve().parents[1]
D = datetime.fromisoformat("2026-12-16T11:35:10+05:30")
CORE = ["forecast", "paper_admission", "data_cycle", "canonical", "shadow", "my_patterns"]
ADVISORY = {"advisory", "provider_switch", "owner_controls", "desk_binding"}
A = {"decision_id": "a" * 20, "type": "ENTRY", "action": "BUY", "side": "CE"}
def sample(): return {"at": D.isoformat(), "mode": "SHADOW_READ_ONLY", "market_open": True, "entry_window": True, "decisions": [A]}

class AdvisoryIndependence(unittest.TestCase):
    def test_core_never_imports_advisory(self):
        bad = []
        for pkg in CORE:
            for f in (SRC / pkg).glob("*.py"):
                if f.name.startswith("test_"): continue
                for n in ast.walk(ast.parse(f.read_text())):
                    names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
                    bad += [f"{f}: {x}" for x in names if x.split(".")[0] in ADVISORY]
        self.assertEqual(bad, [])
    def test_gate_output_identical_with_advisory_blocked(self):
        def run():
            with tempfile.TemporaryDirectory() as t:
                p = Path(t); (p / "s").write_text(json.dumps(sample()))
                return process(p / "s", p / "db", D)
        base = run()
        class Block:
            def find_spec(self, name, path=None, target=None):
                if name.split(".")[0] in ADVISORY: raise ImportError("advisory unavailable")
        sys.meta_path.insert(0, Block())
        try: blocked = run()
        finally: sys.meta_path.pop(0)
        self.assertEqual(base, blocked)
        self.assertFalse(blocked["real_order_authority"])

class BackupRestore(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.p = Path(self.t.name)
    def tearDown(self): self.t.cleanup()
    def audit(self, db, minute):
        write_audit(db, datetime.fromisoformat(f"2026-12-16T11:{minute}:10+05:30"), "f" * 64, [{"candidate_id": "a" * 20}])
    def test_backup_restore_roundtrip_and_integrity(self):
        live, bak = self.p / "live.db", self.p / "bak.db"
        for m in ("30", "31", "32"): self.audit(live, m)
        with sqlite3.connect(live) as a, sqlite3.connect(bak) as b: a.backup(b)
        live.unlink(); shutil.copy(bak, live)
        with sqlite3.connect(live) as d:
            self.assertEqual(d.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(d.execute("SELECT COUNT(*) FROM minutes").fetchone()[0], 3)
        self.audit(live, "33")  # restored store still accepts appends
    def test_restored_store_stays_append_only(self):
        live = self.p / "live.db"; self.audit(live, "30")
        with sqlite3.connect(live) as d:
            for sql in ("DELETE FROM minutes", "UPDATE minutes SET candidates=9"):
                with self.assertRaises(sqlite3.DatabaseError): d.execute(sql)
    def test_rollback_to_prior_backup_loses_only_later_rows(self):
        live, bak = self.p / "live.db", self.p / "bak.db"
        self.audit(live, "30"); shutil.copy(live, bak); self.audit(live, "31")
        shutil.copy(bak, live)
        with sqlite3.connect(live) as d: self.assertEqual(d.execute("SELECT COUNT(*) FROM minutes").fetchone()[0], 1)
    def test_corrupt_store_fails_closed_without_fills(self):
        db = self.p / "bad.db"; db.write_bytes(b"not a database" * 50)
        (self.p / "s").write_text(json.dumps(sample()))
        r = process(self.p / "s", db, D)
        self.assertEqual(r["state"], "waiting_for_audit_reconciliation")
        self.assertEqual(r["scored_fills"], 0); self.assertIsNone(r["pnl"])
        self.assertFalse(r["paper_fill_authority"] or r["real_order_authority"])
    def test_missing_source_is_safe_noop(self):
        r = process(self.p / "none", self.p / "db", D)
        self.assertEqual((r["state"], r["scored_fills"]), ("waiting_for_source", 0))

if __name__ == "__main__": unittest.main()
