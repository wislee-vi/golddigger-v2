"""Constructed data only. Exercise the real staged packages and SQLite."""
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core import contracts as c
from data import ingest
from integration.runner import Coordinator, Opening, features
from neural.evidence import MINUTE, Outcome
from neural.model import Memory, Model
from risk import Evidence

T = datetime(2026, 11, 5, 9, 21, tzinfo=c.IST)
D = T.date().isoformat()
OPTION = dict(expiry="2026-12-29", strike=25000, side="CE", lot_size=50)
I = c.Instrument.from_dict(OPTION)
H = "a" * 64
P = c.Opportunity("trial", I, 100, 90, 150, schema_version=1, timestamp=T, available_at=T,
                  candidate_hash=H, source_hash=H, reason_codes=(c.Reason.PROPOSED,))
E = Evidence(I, True, True, "golden", "trend", 85, False, "synthetic")
A = T + MINUTE
Z = A + 2 * MINUTE


class Study(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "test.db"
        self.opens = {at: Opening(I, at, at, 100, 1000, H) for at in (A, A + MINUTE)}
        self.rows = []
        for n in range(-5, 4):
            t = (T + n * MINUTE).isoformat()
            self.rows.append(dict(instrument=OPTION, instrument_id=I.instrument_id,
                                  observed_at=t, published_at=t, ingested_at=t, available_at=t,
                                  open=100, high=151 if n == 3 else 101, low=99,
                                  close=100, volume=2000))

    def study(self, value=500, units=400):
        meta = dict(exchange="NSE", session_date=D, kind="synthetic")
        early = (T - 10 * MINUTE).isoformat()
        docs = dict(calendar=dict(meta, available_at=early, opens="09:15", closes="09:24"),
                    master=dict(meta, available_at=early, monthly=[OPTION], indices=[]),
                    source=dict(meta, source_id="fixture", rows=self.rows))
        raw = {k: json.dumps(v).encode() for k, v in docs.items()}
        pins = {k: sha256(v).hexdigest() for k, v in raw.items()}
        report = ingest(self.db, D, "synthetic", raw, pins, (Z + MINUTE).isoformat())
        self.assertEqual(report["status"], "canonical", report)
        f = features(self.db, P)
        history = []
        if f and value is not None:
            for n in (1, 2, 3):
                delta = timedelta(days=n)
                bars = tuple(replace(x, observed_at=x.observed_at-delta,
                                     available_at=x.available_at-delta) for x in f.bars)
                past = replace(f, timestamp=T-delta, bars=bars)
                history.append(Outcome(past, 5, past.maturity(5), H, "enter", "target", value))
        return Coordinator(self.db, H, Memory(tuple(history), Model(minimum=3)), units)

    def test_closed(self):
        s = self.study()
        r = s.run(P, E, self.opens, Z)
        self.assertEqual(r.reason, "target")
        self.assertEqual([(e.timestamp, e.price) for e in r.events], [(A, 100.5), (Z, 149.25)])
        self.assertEqual(r.net, 19400)
        self.assertEqual(s.book.closed.equity, 119400)
        self.assertEqual(s.book.daily[T.date()], r.net)
        self.assertIsNone(s.book.position)
        self.assertIsNone(s.book.pending)
        self.assertEqual(s.book.last_exit, r.events[-1])

    def test_stop_first(self):
        self.rows[-1]["low"] = 89
        s = self.study()
        r = s.run(P, E, self.opens, Z)
        self.assertEqual((r.reason, r.net), ("stop", -4480))
        self.assertEqual(s.book.losses[T.date(), I.side], 1)

    def test_late_signal(self):
        self.rows[5]["available_at"] = A.isoformat()
        s = self.study()
        self.assertEqual(s.run(P, E, self.opens, Z).reason, "missing_or_mismatched_signal")
        self.assertIsNone(s.book.last)

    def test_late_first_close_preserves_entry(self):
        self.rows[-2]["available_at"] = Z.isoformat()
        self.check_gap(self.study())

    def check_gap(self, s):
        r = s.run(P, E, self.opens, Z)
        self.assertEqual((r.reason, len(r.events), r.net), ("unresolved", 1, None))
        self.assertEqual(s.book.position.state.status, c.Status.UNRESOLVED)
        self.assertFalse(s.book.mark_valid)
        self.assertEqual(s.run(P, E, self.opens, Z).reason, "blocked")
        self.assertEqual(s.book.closed.equity, 100000)

    def test_held_gap(self):
        del self.opens[A + MINUTE]
        self.check_gap(self.study())

    def test_entry_evidence(self):
        s = self.study()
        q = self.opens[A]
        for i, bad in enumerate((None, replace(q, available_at=Z), replace(q, units=399),
                                 replace(q, instrument=replace(I, lot_size=65)))):
            p = replace(P, opportunity_id=str(i))
            # Independent fresh studies for alternative scenarios.
            alt = Coordinator(self.db, H, s.memory, 400)
            r = alt.run(p, E, {A: bad}, Z)
            self.assertEqual((r.reason, r.events), ("unavailable_entry", ()))
            self.assertIsNone(alt.book.pending)
            self.assertIsNone(alt.book.position)

    def test_veto(self):
        s = self.study()
        for i, e in enumerate((replace(E, fresh=False), replace(E, valid=False),
                               replace(E, monthly_contract=replace(I, strike=25100)))):
            self.assertFalse(s.run(replace(P, opportunity_id=str(i)), e, {}, Z).events)
            self.assertIsNone(s.book.pending)

    def test_neural_abstention(self):
        s = self.study(100)
        self.assertEqual(s.run(P, E, {}, Z).reason, "nonpositive_lower_bound")
        self.assertIsNone(s.book.pending)
        self.assertEqual(s.run(P, E, {}, Z).reason, "exposure_or_duplicate")

    def test_empty_memory(self):
        s = self.study(None)
        self.assertEqual(s.run(P, E, {}, Z).reason, "low_support")
        self.assertIsNone(s.book.pending)

    def test_plan_breach(self):
        self.opens[A] = replace(self.opens[A], price=120)
        s = self.study()
        self.assertEqual(s.run(P, E, self.opens, Z).reason, "exit_pending")
        self.assertEqual(s.book.position.state.status, c.Status.EXIT_PENDING)
        self.assertTrue(s.blocked)

    def test_cutoff(self):
        s = self.study()
        r = s.run(P, E, self.opens, A)
        self.assertEqual((r.reason, len(r.events), r.net), ("unresolved", 1, None))
        self.assertTrue(s.blocked)

    def test_gap_stop(self):
        self.opens[A + MINUTE] = replace(self.opens[A + MINUTE], price=80)
        self.rows[-1].update(open=80, low=79)
        s = self.study()
        r = s.run(P, E, self.opens, Z)
        self.assertEqual(r.reason, "gap_stop")
        self.assertEqual((r.events[-1].timestamp, r.events[-1].price), (A + MINUTE, 79.6))
        self.assertEqual(r.net, -8460)

    def test_missing_volume(self):
        del self.rows[-1]["volume"]
        self.check_gap(self.study())

    def test_open_conflict(self):
        self.rows[-2]["open"] = 101
        self.check_gap(self.study())

    def test_before_open(self):
        s = self.study()
        r = s.run(P, E, self.opens, T)
        self.assertEqual((r.reason, r.events), ("open_not_yet_available", ()))
        self.assertIsNone(s.book.pending)

    def test_wrong_quantity(self):
        s = self.study(units=50)
        self.assertEqual(s.run(P, E, self.opens, Z).reason, "scenario_quantity")
        self.assertIsNone(s.book.pending)

    def test_identity(self):
        s = self.study()
        for other in (replace(I, strike=24900), replace(I, lot_size=65),
                      replace(I, side=c.Side.PE), replace(I, expiry=I.expiry-timedelta(days=1))):
            self.assertIsNone(features(self.db, replace(P, instrument=other)))
