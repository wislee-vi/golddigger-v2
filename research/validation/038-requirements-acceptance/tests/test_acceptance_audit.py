import json
import unittest
from unittest.mock import patch

from acceptance_audit import models as audit


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(audit.FILE.read_text(encoding="utf8"), object_pairs_hook=audit.unique)

    def test_reviewed_snapshot(self):
        self.assertIn("NOT_CERTIFIED", audit.check(self.record))

    def test_model_coverage(self):
        models = self.record["models"]
        self.assertEqual(set(models), {f"ML{i:02}" for i in range(1, 13)})
        for i, row in enumerate(models.values()):
            self.assertEqual(row["run"], str(29+i//2))
            self.assertEqual(set(row["evidence"]), set(audit.LEVELS))
            self.assertEqual({k for k, v in row["evidence"].items() if v},
                             {"code_present", "synthetic_tested"})
        for key in ("ML02", "ML03"):
            self.assertIn("quantum kernel SVC", models[key]["quantum_requirement"])

    def test_gate_coverage_and_forward_distinction(self):
        gates = self.record["gates"]
        self.assertEqual(set(gates), {f"G{i:02}" for i in range(1, 16)})
        for key, phrase in (("G09", "30 forward paper sessions"),
                            ("G10", "50 reconciled forward paper trades"),
                            ("G15", "30 forward sessions of recorded flags")):
            self.assertIn(phrase, gates[key]["requirement"])
        self.assertEqual(gates["G11"]["status"], "NOT_MET")
        self.assertFalse(any(g["status"] == "MET" for g in gates.values()))

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            json.loads('{"G01":0,"G01":1}', object_pairs_hook=audit.unique)

    def test_missing_gate(self):
        del self.record["gates"]["G03"]
        with self.assertRaises(ValueError):
            audit.check(self.record)

    def test_unearned_claims(self):
        for level in audit.LEVELS[2:]:
            evidence = self.record["models"]["ML01"]["evidence"]
            evidence[level] = True
            with self.assertRaises(ValueError):
                audit.check(self.record)
            evidence[level] = False
        self.record["gates"]["G12"]["status"] = "MET"
        with self.assertRaises(ValueError):
            audit.check(self.record)

    def test_missing_inputs(self):
        with patch.object(audit, "ROOT", audit.FILE):
            with self.assertRaises(OSError):
                audit.check(self.record)

    def test_evidence_drift(self):
        changed = audit.snapshot()
        changed["sha256"]["inputs/QUANTUM-ML.md"] = "0"*64
        with patch.object(audit, "snapshot", return_value=changed):
            with self.assertRaisesRegex(ValueError, "drift"):
                audit.check(self.record)
