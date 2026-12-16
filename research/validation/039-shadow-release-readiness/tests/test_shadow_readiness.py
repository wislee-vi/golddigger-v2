import json
from pathlib import Path
import unittest
from unittest.mock import patch

from shadow_release import readiness as r


class Readiness(unittest.TestCase):
    def denied(self, report):
        self.assertEqual(report["shadow_on_fresh_data"], "NO_GO")
        self.assertEqual(report["certification"], "NOT_CERTIFIED")
        self.assertEqual(report["real_money_release"], "NO_GO")

    def test_real_synthetic_worker(self):
        result = r.check()
        self.denied(result)
        self.assertEqual(result["local_research"], "GO_SYNTHETIC_ONLY", result)
        self.assertEqual(result["separate_smokes"], {
            "cutoff": "UNRESOLVED", "retry": "blocked", "shadow_models": 12})
        self.assertEqual(set(result["gates"]), {f"G{i:02}" for i in range(1, 16)})
        for gate, status in result["gates"].items():
            self.assertIn(gate, result["blockers"])
            expected = "NOT_MET" if gate in ("G01", "G02", "G05", "G11", "G12") else "UNTESTED"
            self.assertEqual(status, expected)

    def test_missing_and_edited_manifest(self):
        edited = json.loads(r.MANIFEST.read_bytes())
        edited.update(production_approval=True, verified_labels=12, positions="clear")
        for gate in edited["gates"].values():
            gate["status"] = "MET"
        for payload in (FileNotFoundError(), json.dumps(edited).encode(), b"{}"):
            with patch.object(Path, "read_bytes", side_effect=[payload]), patch.object(r, "run_smoke") as run:
                result = r.check()
                self.denied(result)
                self.assertEqual(result["local_research"], "NO_GO")
                self.assertEqual(result["manifest"], "UNVERIFIED")
                run.assert_not_called()

    def test_candidate_drift(self):
        original = Path.read_bytes
        def changed(path):
            if str(path).endswith("/risk_reconciliation/models.py"):
                return b"changed"
            return original(path)
        with patch.object(Path, "read_bytes", changed), patch.object(r, "run_smoke") as run:
            result = r.check()
            self.denied(result)
            self.assertIn("candidate mismatch", result["error"])
            self.assertEqual(result["local_research"], "NO_GO")
            run.assert_not_called()

    def test_worker_failure(self):
        with patch.object(r, "run_smoke", side_effect=RuntimeError("fixture failure")):
            result = r.check()
            self.denied(result)
            self.assertEqual(result["local_research"], "NO_GO")
            self.assertIn("fixture failure", result["error"])

    def test_incomplete_worker_evidence(self):
        with patch.object(r.subprocess, "run", return_value=r.subprocess.CompletedProcess(
                [], 0, '{"shadow_models": 12}', "")):
            result = r.check()
            self.denied(result)
            self.assertEqual(result["local_research"], "NO_GO")
            self.assertIn("unexpected smoke output", result["error"])

    def test_snapshot_prerequisites(self):
        record = r.verify()
        self.assertEqual(record["verified_labels"], 0)
        self.assertIs(record["production_approval"], False)
        self.assertEqual(record["positions"], "UNVERIFIED")
        self.assertEqual(record["roots"]["035"],
                         "/srv/gdv2-research/validation/035-risk-state-reconciliation")
        self.assertEqual(record["roots"]["036"],
                         "/srv/gdv2-research/validation/036-ml-unification")
