"""Only constructed data. Reuse staged fixture builders, never their approval stub."""
import json
import unittest
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256

import test_players_v2 as players
import test_replay as archive
from data import ingest
from integration.runner import Opening, features
from learning import Store
from neural.evidence import MINUTE, Outcome
from neural.model import Memory, Model
from risk import Evidence
from unified import Coordinator, retrospective
from valuation.fair_value import Contract, Snapshot

T = players.T.replace(day=2)
A, Z = T + MINUTE, T + 2*MINUTE
L = players.leg(T, players.CE)
I = L.quote.instrument
F = players.frame(T, L)
H = F.candidate_hash
E = Evidence(I, True, True, "golden", "trend", 100, False, "Big Bull")
C = Contract(I.instrument_id, "CE", I.strike, T.replace(month=12, day=29, hour=15), 50)
V = Snapshot(C, T, T, 25000, 99, 101, 500, 0, 0, .15, .2, "fixture", True, 1, 25, 2)
Q = Opening(I, A, A, 100, 500, H)


class Unified(unittest.TestCase):
    def setUp(self):
        self.fixture = archive.SyntheticReplay()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def study(self, *, late=False, history=True, low=99):
        fixture = self.fixture
        option = dict(archive.LEG, lot_size=50)
        fixture.master["monthly"] = [option]
        rows = []
        for (name, i), row in fixture.rows.items():
            if name == archive.ID:
                row.update(instrument=option, instrument_id=I.instrument_id, close=100,
                           volume=1000, high=151 if i == 32 else 101, low=low if i == 32 else 99)
                if late and i == 30:
                    row["available_at"] = archive.stamp(31)
            rows.append(row)
        docs = dict(calendar=fixture.calendar, master=fixture.master,
                    source=dict(fixture.source, rows=rows))
        raw = {k: json.dumps(v).encode() for k,v in docs.items()}
        db = fixture.root / "bars.db"
        report = ingest(db, archive.DAY, "synthetic", raw,
                        {k: sha256(v).hexdigest() for k,v in raw.items()}, archive.stamp(40))
        self.assertEqual(report["status"], "canonical", report)
        f = features(db, L.quote)
        past = []
        if f and history:
            for n in (1, 2, 3):
                dt = timedelta(days=n)
                bars = tuple(replace(b, observed_at=b.observed_at-dt,
                                     available_at=b.available_at-dt) for b in f.bars)
                x = replace(f, bars=bars, timestamp=T-dt)
                past.append(Outcome(x, 5, x.maturity(5), H, "enter", "target", 500))
        store = Store()
        self.addCleanup(store.db.close)
        return Coordinator(db, H, Memory(tuple(past), Model(minimum=3)), 400, store)

    def test_target(self):
        s = self.study()
        r = s.run(F, E, V, {A: Q}, Z)
        self.assertEqual(r.reason, "target")
        self.assertEqual(r.net, 19400)
        self.assertEqual(s.state.equity, 119400)
        self.assertEqual(s.state.last_fill, s.book.last_exit)
        self.assertEqual(r.events[0].position.instrument, I)
        self.assertEqual(s.store.db.execute("select count(*) from features").fetchone()[0], 1)
        self.assertIn("reserved", s.store.db.execute("select body from records").fetchone()[0])
        with self.assertRaises(ValueError):
            s.run(F, E, V, {}, Z)

    def test_double_touch(self):
        s = self.study(low=89)
        self.assertEqual(s.run(F, E, V, {A: Q}, Z).net, -4480)
        self.assertEqual(s.state.losses, (1, 0))

    def test_no_inferred_capacity(self):
        s = self.study()
        self.assertEqual(s.run(F, E, V, {}, Z).reason, "unavailable_entry")
        self.assertIsNone(s.state.reserved)
        self.assertIsNone(s.book.pending)

    def test_wrong_lot(self):
        q = replace(Q, instrument=replace(I, lot_size=65))
        self.assertEqual(self.study().run(F, E, V, {A: q}, Z).reason, "unavailable_entry")

    def test_cutoff(self):
        s = self.study()
        self.assertEqual(s.run(F, E, V, {A: Q}, A).reason, "unresolved")
        self.assertTrue(s.state.unresolved)
        self.assertEqual(s.state.opened.position, s.book.position.state.position)
        self.assertEqual(s.run(F, E, V, {}, Z).reason, "blocked")

    def test_late(self):
        self.assertEqual(self.study(late=True).run(F, E, V, {}, Z).reason,
                         "missing_or_mismatched_signal")

    def test_risk(self):
        s = self.study()
        self.assertEqual(s.run(F, replace(E, fresh=False), V, {}, Z).reason, "stale")
        self.assertFalse(s.player.decision.approved)

    def test_neural(self):
        s = self.study(history=False)
        self.assertFalse(s.run(F, E, V, {A: Q}, Z).events)
        self.assertTrue(s.neural["abstain"])
        self.assertIsNone(s.book.pending)

    def test_identity(self):
        s = self.study()
        v = replace(V, contract=replace(C, strike=25100))
        self.assertEqual(s.run(F, E, v, {A: Q}, Z).reason, "contract_mismatch")
        self.assertIsNone(s.book.pending)

    def test_diagnostic(self):
        self.fixture.write()
        r = retrospective(self.fixture.root, archive.ID)
        self.assertEqual(r["executable_replay"]["status"], "BLOCKED")
        self.assertEqual(r["estimated_only"]["liquidity"], "unknown")

    def test_advanced_shadow(self):
        from neural.evidence import Bar, Features
        from neural_advanced import fit

        def spot(t):
            times = [t-i*MINUTE for i in reversed(range(6))]
            return Features(tuple(Bar("NIFTY", x, x, 25000, H) for x in times), t, H)

        prior = spot(T-timedelta(days=3))
        label = Outcome(prior, 5, prior.maturity(5), H, "direction", "move", .01)
        start = T.replace(hour=0, minute=0)
        s = self.study()
        s.models = (fit((label,), 5, H, start-timedelta(days=2), start),)
        s.run(F, E, V, {}, Z, spot=spot(T))
        self.assertEqual(s.shadow.reason, "insufficient_calibration")
        self.assertEqual(s.shadow.direction, "unknown")

    def test_breach_preserves_exposure(self):
        s = self.study()
        r = s.run(F, E, V, {A: replace(Q, price=130)}, Z)
        self.assertEqual(r.reason, "exit_pending")
        self.assertTrue(s.state.exit_pending)
        self.assertEqual(s.state.opened.position, s.book.position.state.position)
        self.assertIsNone(r.net)

    def test_missing_value(self):
        s = self.study()
        self.assertEqual(s.run(F, E, None, {A: Q}, Z).reason, "missing_snapshot")
        self.assertIsNone(s.journal[-1][-1].reserved)
        self.assertFalse(list(s.store.read("audit", T-MINUTE)))
        self.assertEqual(next(s.store.read("audit", T))["reason"], "missing_snapshot")

    def test_audit_failure_latches(self):
        import sqlite3
        s = self.study()
        s.store.db.execute("""CREATE TRIGGER fail BEFORE INSERT ON records
                              BEGIN SELECT RAISE(ABORT, 'failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            s.run(F, E, V, {A: Q}, Z)
        self.assertIsNone(s.book.pending)
        self.assertIsNone(s.state.reserved)
        self.assertEqual(s.run(F, E, V, {A: Q}, Z).reason, "blocked")

    def test_invalid_frame(self):
        s = self.study()
        r = s.run(replace(F, validated=False), E, V, {A: Q}, Z)
        self.assertEqual(r.reason, "data_quality")
        self.assertFalse(s.book.seen)

    def test_cooldown_after_reconciliation(self):
        s = self.study()
        s.run(F, E, V, {A: Q}, Z)
        t = Z + MINUTE
        r = s.run(players.frame(t, players.leg(t, players.CE)), E, V, {}, t)
        self.assertEqual(r.reason, "cooldown")
        self.assertEqual(s.state.entries, (1, 0))
        self.assertEqual(s.book.closed.equity, 119400)

    def test_late_held_close(self):
        self.fixture.rows[archive.ID, 32]["available_at"] = archive.stamp(33)
        s = self.study()
        r = s.run(F, E, V, {A: Q}, Z)
        self.assertEqual(r.reason, "unresolved")
        self.assertEqual(len(r.events), 1)
        self.assertFalse(s.book.mark_valid)
        self.assertTrue(s.state.unresolved)

    def test_scenario_quantity(self):
        s = self.study()
        s.engine.units = 50
        self.assertEqual(s.run(F, E, V, {A: Q}, Z).reason, "scenario_quantity")
        self.assertIsNone(s.book.pending)
        self.assertIsNone(s.state.reserved)
