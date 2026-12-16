"""Entirely synthetic, including dates, master, provenance and prices."""
import json
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from core.contracts import Instrument
from replay.adapter import load
from replay.runner import run, reconcile

DAY = "2026-11-02"
LEG = dict(expiry="2026-12-29", strike=25000, side="CE", lot_size=65)
ID = Instrument.from_dict(LEG).instrument_id


def stamp(i):
    return f"{DAY}T09:{i:02d}:00+05:30"


class SyntheticReplay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        meta = dict(session_date=DAY, exchange="NSE", kind="synthetic")
        self.calendar = dict(meta, opens="09:24", closes="09:35", available_at=stamp(20))
        self.master = dict(meta, indices=["NIFTY"], monthly=[LEG], available_at=stamp(20))
        self.rows = {}
        for name in (ID, "NIFTY"):
            for i in range(25, 36):
                self.rows[name, i] = dict(instrument_id=name, instrument=LEG if name == ID else None,
                    observed_at=stamp(i), published_at=stamp(i), ingested_at=stamp(i),
                    available_at=stamp(i), open=100, high=105, low=99, close=105 if i==30 else 100)
        self.rows[ID, 32].update(low=85, high=125)
        self.source = dict(meta, source_id="synthetic-fixture")
        self.att = dict(session_date=DAY, kind="synthetic", vintage_at=stamp(40),
                        vintage_verified=True, identity_verified=True,
                        closed_minutes_verified=True, sanitized=True, one_minute=True)

    def write(self):
        self.source["rows"] = list(self.rows.values())
        pins = {}
        for key in ("calendar", "master", "source"):
            raw = json.dumps(getattr(self, key)).encode()
            (self.root / (key+".json")).write_bytes(raw)
            pins[key] = sha256(raw).hexdigest()
        (self.root / "attestation.json").write_text(json.dumps(dict(self.att, sha256=pins)))

    def result(self, name=ID):
        self.write()
        return run(load(self.root), name)

    def base(self):
        return self.result()["estimated_only"]["scenarios"][1]

    def test_timing_costs_and_ambiguity(self):
        report = self.result()
        self.assertEqual(report["executable_replay"]["status"], "BLOCKED")
        cases = report["estimated_only"]["scenarios"]
        trade, = cases[1]["trades"]
        self.assertEqual([trade[k].minute for k in ("signal_at", "entry_open", "confirmed_at")],
                         [30, 31, 32])
        self.assertEqual(trade["reason"], "both_stop_first")
        self.assertEqual(trade["net"], Decimal("-811.75"))
        self.assertLess(cases[3]["session_net"], cases[0]["session_net"])
        self.assertEqual(cases[4]["session_net"], trade["net"]-100)

    def test_no_volume_evidence_or_future_signal(self):
        a = self.result()
        self.rows[ID, 32].update(volume=999999, high=500)
        b = self.result()
        self.assertEqual(a["signals"], b["signals"])
        self.assertEqual(a["estimated_only"], b["estimated_only"])
        self.assertEqual(b["executable_replay"]["status"], "BLOCKED")

    def test_held_gap_never_rolls(self):
        self.rows[ID, 32].update(low=99, high=105)
        other = dict(LEG, strike=25100)
        self.master["monthly"].append(other)
        self.rows[ID, 33].update(instrument=other, instrument_id=Instrument.from_dict(other).instrument_id)
        self.rows[ID, 34].update(low=10)
        result = self.base()
        self.assertEqual(result["unresolved"]["blocked_at"].minute, 33)
        self.assertIsNone(result["session_net"])
        self.assertFalse(result["trades"])

    def test_end_unresolved(self):
        self.rows[ID, 32].update(low=99, high=105)
        self.assertEqual(self.base()["unresolved"]["reason"], "session_end_unresolved")

    def test_adverse_and_favourable_gap(self):
        self.rows[ID, 32].update(low=99, high=105)
        for opening, ref in [(70, 70), (140, 120)]:
            self.rows[ID, 33].update(open=opening, high=150, low=65)
            self.assertEqual(self.base()["trades"][0]["sell_reference"], ref)

    def test_late_and_absent(self):
        self.rows[ID, 29]["available_at"] = stamp(30)
        self.assertFalse(self.result()["signals"])
        self.rows[ID, 29]["available_at"] = stamp(29)
        del self.rows[ID, 31]
        self.assertFalse(self.base()["trades"])
        self.assertEqual(self.result()["audit"]["missing"], [[ID, stamp(31)]])

    def test_identity_and_duplicate(self):
        self.rows[ID, 30]["instrument"] = dict(LEG, lot_size=1)
        with self.assertRaises(ValueError):
            self.result()
        self.rows[ID, 30]["instrument"] = LEG
        self.rows["extra", 1] = self.rows[ID, 30]
        with self.assertRaises(ValueError):
            self.result()

    def test_proof_and_pins(self):
        self.write()
        (self.root / "source.json").write_text("{}")
        with self.assertRaises(ValueError):
            load(self.root)
        for k in ("identity_verified", "vintage_verified", "one_minute", "closed_minutes_verified"):
            self.att[k] = 1
            with self.assertRaises(ValueError):
                self.result()
            self.att[k] = True
        self.att["vintage_at"] = stamp(34)
        with self.assertRaises(ValueError):
            self.result()

    def test_reconciliation(self):
        trade, = self.base()["trades"]
        for bad in ([trade, trade], [dict(trade, net=0)], [dict(trade, exit_units=1)],
                    [dict(trade, cumulative_net=1)], [dict(trade, instrument_id="ATM")]):
            with self.assertRaises(ValueError):
                reconcile(bad, ID, 65, 50, 100)

    def test_index_only_cli(self):
        self.master["monthly"] = []
        self.rows = {k:v for k,v in self.rows.items() if k[0]=="NIFTY"}
        self.write()
        cmd = [sys.executable, "-B", "-m", "replay.runner", str(self.root)]
        output = subprocess.check_output(cmd)
        self.assertEqual(output, subprocess.check_output(cmd))
        report = json.loads(output)
        self.assertEqual(report["underlying_only"]["mean_points"], "-5")
        self.assertNotIn("estimated_only", report)
        self.assertEqual(report["audit"]["kind"], "synthetic")

    def test_delayed_held_and_missing_entry(self):
        self.rows[ID, 32].update(low=99, high=105)
        self.rows[ID, 33]["available_at"] = stamp(34)
        self.assertEqual(self.base()["unresolved"]["blocked_at"].minute, 33)
        del self.rows[ID, 32]
        case = self.base()
        self.assertFalse(case["trades"])
        self.assertIsNone(case["session_net"])
        self.assertEqual(case["skipped"][0][1], "entry_interval_unavailable")

    def test_two_nonoverlapping_trades(self):
        self.rows[ID, 32].update(close=110)
        self.rows[ID, 34].update(high=125)
        case = self.base()
        first, second = case["trades"]
        self.assertEqual(first["confirmed_at"], second["signal_at"])
        self.assertEqual(first["net"] + second["net"], case["session_net"])
