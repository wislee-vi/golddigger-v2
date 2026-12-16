import json
import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timedelta, timezone

from core import contracts as c
from core.events import EventEnvelope

T = datetime.fromisoformat("2026-11-02T10:00:00+05:30")
D = timedelta(minutes=1)
H = "a" * 64
CE = c.Instrument(date(2026, 12, 29), 25000, c.Side.CE, 65)
PE = replace(CE, side=c.Side.PE)
P = c.PositionRef("trade-1", CE, 65)


def samples():
    def meta(reason):
        return dict(schema_version=1, timestamp=T, available_at=T-D,
                    candidate_hash=H, source_hash="b"*64, reason_codes=(reason,))
    r = c.Reason
    return (
        c.FeatureFrame(CE, T-2*D, 120, **meta(r.OBSERVED)),
        c.Opportunity("opp", CE, 120, 100, 180, **meta(r.PROPOSED)),
        c.HandoverIntent(P, PE, T+D, **meta(r.HANDOVER)),
        c.RiskDecision("opp", CE, False, 0, **meta(r.BUDGET)),
        c.ExecutionEvent(P, c.Action.ENTRY, T-2*D, 120, **meta(r.PAPER_FILL)),
        c.PositionState(P, c.Status.OPEN, 120, 100, **meta(r.OPEN)),
        c.OutcomeLabel("opp", CE, T-3*D, T-2*D, -500, **meta(r.MATURED)),
        c.PatternEvidence("pattern", CE, T-2*D, 12, 0.4, **meta(r.EVIDENCE)),
        c.ExperimentManifest("run", H, H, H, 0, **meta(r.EXPERIMENT)),
        c.ReleaseManifest("run", H, "c"*64, **meta(r.REVIEW_PENDING)),
    )


class Contracts(unittest.TestCase):
    def test_roundtrip(self):
        for record in samples():
            with self.subTest(schema=type(record)):
                for obj in (record, EventEnvelope(1, record)):
                    raw = obj.to_json()
                    self.assertEqual(raw, json.dumps(json.loads(raw), sort_keys=True,
                                                     separators=(",", ":"), allow_nan=False))
                    restored = type(obj).from_json(raw)
                    self.assertEqual(obj, restored)
                    self.assertEqual(raw, restored.to_json())
                    with self.assertRaises(FrozenInstanceError):
                        obj.timestamp = T
                self.assertEqual(record.to_json(), replace(record, timestamp=T.astimezone(timezone.utc)).to_json())

    def invalid(self, obj, **changes):
        for key, value in changes.items():
            with self.subTest(schema=type(obj), key=key, value=value):
                with self.assertRaises(ValueError):
                    replace(obj, **{key: value})

    def test_common(self):
        for obj in samples():
            self.invalid(obj, schema_version=True, timestamp=T.replace(tzinfo=None),
                         available_at=T+D, source_hash="bad", candidate_hash="z"*64,
                         reason_codes=())
            for reasons in ([*obj.reason_codes], obj.reason_codes*2, ("UNKNOWN",),
                            (c.Reason.OPEN if type(obj) is not c.PositionState else c.Reason.BUDGET,)):
                self.invalid(obj, reason_codes=reasons)

    def test_specific(self):
        f, o, h, r, e, p, l, a, x, m = samples()
        self.invalid(f, observed_at=T, close=float("nan"))
        self.invalid(o, stop=120, target=float("inf"), opportunity_id=" ")
        self.invalid(h, target=CE, expires_at=T)
        self.invalid(r, approved=True, quantity=65)
        approved = replace(r, approved=True, quantity=65, reason_codes=(c.Reason.APPROVED,))
        self.invalid(approved, quantity=66)
        self.invalid(e, decision_at=T-D, price=0)
        self.invalid(p, status=c.Status.UNRESOLVED, stop=-1)
        self.invalid(l, matured_at=T, decision_at=T, net_pnl=float("-inf"))
        self.invalid(a, history_available_at=T, samples=0, probability=1.1)
        self.invalid(x, seed=True, data_hash="x", config_hash="", code_hash="1")
        self.invalid(m, rollback_hash=H, experiment_id="", review_hash="bad")

    def test_identity(self):
        self.invalid(CE, expiry=T, strike="ATM", side="CE", lot_size=False)
        self.invalid(P, quantity=64, position_id="")
        self.assertNotEqual(CE.instrument_id, PE.instrument_id)
        obj = samples()[4]
        event = EventEnvelope(1, obj)
        self.invalid(event, sequence=0, payload=CE)
        self.assertNotEqual(event.event_id, replace(event, sequence=2).event_id)
        for field, value in (("position_id", "other"), ("strike", 25100), ("side", "PE")):
            raw = json.loads(event.to_json())
            ref = raw["payload"]["position"]
            (ref if field == "position_id" else ref["instrument"])[field] = value
            with self.assertRaises(ValueError):
                EventEnvelope.from_json(json.dumps(raw))

    def test_wire(self):
        raw = samples()[0].to_json()
        for bad in ('{"close":1,'+raw[1:], raw.replace('120', 'NaN'),
                    raw.replace('Z"', '"'), raw.replace('OBSERVED', 'UNKNOWN'),
                    raw.replace('T04:', ' 04:'), raw.replace('Z"', '-00:00"')):
            with self.assertRaises(ValueError):
                c.FeatureFrame.from_json(bad)
        for key in ("future_return", "label", "instrument_id", "approved"):
            with self.assertRaises(ValueError):
                c.FeatureFrame.from_json(json.dumps(dict(json.loads(raw), **{key: 1})))

    def test_links(self):
        _, proposal, intent, risk, fill, state, label, *_ = samples()
        proposal = replace(proposal, timestamp=T-D)
        risk.check_opportunity(proposal)
        label.check_opportunity(replace(proposal, timestamp=T-3*D, available_at=T-3*D))
        for bad in (replace(proposal, instrument=PE), replace(proposal, opportunity_id="other"),
                    replace(proposal, timestamp=T+D), replace(proposal, candidate_hash="e"*64)):
            with self.assertRaises(ValueError):
                risk.check_opportunity(bad)
        for record in (intent, fill, state):
            record.check_position(P)
            for bad in (replace(P, instrument=PE), replace(P, quantity=130),
                        replace(P, position_id="other")):
                with self.assertRaises(ValueError):
                    record.check_position(bad)
        with self.assertRaises(ValueError):
            label.check_opportunity(proposal)

    def test_envelope_fields(self):
        obj = json.loads(EventEnvelope(1, samples()[0]).to_json())
        for key, val in (("event_type", "Opportunity"), ("schema_version", True),
                         ("event_id", "b"*64), ("sequence", 2), ("timestamp", None)):
            with self.assertRaises(ValueError):
                EventEnvelope.from_json(json.dumps(dict(obj, **{key: val})))

    def test_expiry_and_missing_quotes(self):
        f, _, _, _, _, p, *_ = samples()
        expired = replace(CE, expiry=date(2026, 11, 1))
        self.invalid(f, instrument=expired)
        unresolved = replace(p, status=c.Status.UNRESOLVED,
                             position=replace(P, instrument=expired),
                             reason_codes=(c.Reason.MISSING_QUOTE,))
        self.assertEqual(unresolved, c.PositionState.from_json(unresolved.to_json()))
        self.invalid(unresolved, reason_codes=(c.Reason.CLOSED,))
