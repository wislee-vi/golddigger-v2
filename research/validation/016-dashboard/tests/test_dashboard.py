"""Entirely synthetic renderer fixtures."""
import subprocess
import sys
import unittest
from html import escape

from dashboard.report import render_report


def render(**fields):
    return render_report({"source": "synthetic", **fields})


class DashboardTests(unittest.TestCase):
    def test_missing_vs_zero(self):
        page = render(counts={"sessions": 0})
        self.assertIn("Sessions</td><td>0", page)
        self.assertIn("Paper trades</td><td>Unknown", page)
        self.assertEqual(page.count("Abstain · missing evidence"), 5)
        self.assertNotIn("Compliant", page)
        self.assertIn("NOT_CERTIFIED", page)

    def test_provenance(self):
        for source in ("observed", "estimated", "synthetic"):
            self.assertIn("<strong>" + source, render(source=source))
        for bad in ({}, {"source": "live"}, {"source": "synthetic", "execute": True}):
            with self.assertRaises(ValueError):
                render_report(bad)

    def test_risk(self):
        page = render(risk=dict(checked=4, planned_risk=3, whole_lot=4, realized_breaches=1))
        self.assertIn("3</td><td>4</td><td>Breach", page)
        self.assertEqual(page.count("Compliant"), 1)
        self.assertIn("Realized breaches · 1", page)
        self.assertNotIn("Compliant", render(risk=dict(checked=0, exposure=0)))

    def test_invalid_counts(self):
        for bad in [dict(counts={"sessions": x}) for x in (-1, True, 2.1, "4")] + [
                dict(counts=dict(decisions=1, abstentions=2)),
                dict(risk=dict(checked=2, whole_lot=3)), dict(risk=dict(exposure=0))]:
            with self.assertRaises(ValueError):
                render(**bad)

    def test_direction(self):
        row = dict(minutes=15, up=.2, down=.3, range=.5, uncertainty="wide")
        page = render(forecasts=[row, dict(minutes=5, abstain="stale")])
        self.assertIn("0.2</td><td>0.3</td><td>0.5</td><td>wide", page)
        self.assertIn("Abstain · stale", page)
        self.assertEqual(page.count("missing evidence"), 3)
        for change in (dict(up=.7), dict(up=float("nan")), dict(up=True),
                       dict(minutes=6), dict(uncertainty=""), dict(abstain="stale")):
            with self.assertRaises(ValueError):
                render(forecasts=[{**row, **change}])
        with self.assertRaises(ValueError):
            render(forecasts=[row, row])

    def test_passive_review(self):
        states = ["pending", "approved", "rejected"]
        page = render(proposals=[dict(name="test", status=s) for s in states])
        for state in states:
            self.assertIn(f"<td>{state}</td>", page)
        for tag in ("<script", "<button", "<form", "<a ", "<input", "<iframe"):
            self.assertNotIn(tag, page)
        with self.assertRaises(ValueError):
            render(proposals=[dict(name="test", status="apply")])

    def test_untrusted_text(self):
        attack = """</td><script>alert("'&")</script>"""
        fields = dict(notes={"gaps": attack}, costs={"fees": attack},
                      forecasts=[dict(minutes=60, abstain=attack)],
                      proposals=[dict(name=attack, status="pending", reason=attack)])
        page = render(**fields)
        self.assertEqual(page.count(escape(attack)), 5)
        self.assertNotIn("<script", page)
        self.assertEqual(page, render(**fields))

    def test_cli(self):
        def run(data):
            return subprocess.run([sys.executable, "-B", "-m", "dashboard.report"],
                                  input=data, capture_output=True)
        result = run(b'{"source":"synthetic"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode(), render())
        bad = run(b'{"source":"synthetic","source":"observed"}')
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(bad.stdout)
