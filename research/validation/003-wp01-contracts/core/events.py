"""Content-addressed event envelope for closed, versioned research payloads."""
from dataclasses import dataclass
from hashlib import sha256

from . import contracts as c

TYPES = {cls.__name__: cls for cls in (
    c.FeatureFrame, c.Opportunity, c.HandoverIntent, c.RiskDecision,
    c.ExecutionEvent, c.PositionState, c.OutcomeLabel, c.PatternEvidence,
    c.ExperimentManifest, c.ReleaseManifest,
)}


@dataclass(frozen=True)
class EventEnvelope:
    sequence: int
    payload: c.Record

    def __post_init__(self):
        c.require(type(self.sequence) is int and self.sequence > 0, "invalid sequence")
        c.require(type(self.payload) in TYPES.values(), "unsupported payload")

    def _body(self):
        return dict(sequence=self.sequence, event_type=type(self.payload).__name__,
                    schema_version=self.payload.schema_version, payload=self.payload.to_dict())

    @property
    def event_id(self):
        return sha256(c.canonical(self._body()).encode("utf-8")).hexdigest()

    def to_json(self):
        return c.canonical(dict(self._body(), event_id=self.event_id))

    @classmethod
    def from_json(cls, raw):
        obj = c.parse(raw)
        c.require(type(obj) is dict and set(obj) == {
            "sequence", "event_type", "schema_version", "payload", "event_id"
        }, "invalid envelope")
        kind = obj["event_type"]
        c.require(type(kind) is str and kind in TYPES, "unknown event type")
        event = cls(obj["sequence"], TYPES[kind].from_dict(obj["payload"]))
        c.require(type(obj["schema_version"]) is int and obj["schema_version"] == event.payload.schema_version
                  and obj["event_id"] == event.event_id, "event identity mismatch")
        return event
