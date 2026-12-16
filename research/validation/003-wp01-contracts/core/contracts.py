"""Version 1 immutable research records. No policy evaluation or I/O."""
from dataclasses import dataclass, fields
from datetime import date, datetime, timedelta, timezone
from enum import Enum
import json
import math
import re

IST = timezone(timedelta(hours=5, minutes=30))
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]"
                   r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])")


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Side(Enum):
    CE = "CE"
    PE = "PE"


class Action(Enum):
    ENTRY = "ENTRY"
    EXIT = "EXIT"


class Status(Enum):
    OPEN = "OPEN"
    EXIT_PENDING = "EXIT_PENDING"
    UNRESOLVED = "UNRESOLVED"
    CLOSED = "CLOSED"


class Reason(Enum):
    OBSERVED = "OBSERVED"
    PROPOSED = "PROPOSED"
    HANDOVER = "HANDOVER"
    APPROVED = "APPROVED"
    BUDGET = "BUDGET"
    MISSING_QUOTE = "MISSING_QUOTE"
    STALE_QUOTE = "STALE_QUOTE"
    COOLDOWN = "COOLDOWN"
    PAPER_FILL = "PAPER_FILL"
    OPEN = "OPEN"
    EXIT_PENDING = "EXIT_PENDING"
    CLOSED = "CLOSED"
    MATURED = "MATURED"
    EVIDENCE = "EVIDENCE"
    EXPERIMENT = "EXPERIMENT"
    REVIEW_PENDING = "REVIEW_PENDING"


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def parse(raw):
    require(type(raw) is str, "JSON text required")
    return json.loads(raw, object_pairs_hook=_unique)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _encode(value):
    if isinstance(value, Schema):
        return {f.name: _encode(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple):
        return [_encode(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat(timespec="microseconds").replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _decode(kind, value):
    if kind == tuple[Reason, ...]:
        require(type(value) is list, "reason array required")
        return tuple(Reason(item) for item in value)
    if issubclass(kind, Schema):
        return kind.from_dict(value)
    if issubclass(kind, Enum):
        return kind(value)
    if kind is datetime:
        require(type(value) is str and STAMP.fullmatch(value)
                and not value.endswith("-00:00"), "explicit timestamp required")
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    if kind is date:
        require(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value),
                "exact date required")
        return date.fromisoformat(value)
    return value


class Schema:
    def __post_init__(self):
        for field in fields(self):
            name, kind = field.name, field.type
            value = getattr(self, name)
            if kind is float:
                require(type(value) in (int, float) and abs(value) <= 2**53
                        and math.isfinite(value), name)
                object.__setattr__(self, name, float(value) if value else 0.0)
            elif kind == tuple[Reason, ...]:
                require(type(value) is tuple and value and all(type(r) is Reason for r in value)
                        and len(set(value)) == len(value), name)
            else:
                require(type(value) is kind, name)
            if kind is datetime:
                require(value.utcoffset() is not None, name)
                try:
                    object.__setattr__(self, name, value.astimezone(timezone.utc))
                except OverflowError as exc:
                    raise ValueError(name) from exc
            if kind is str:
                pattern = r"[0-9a-f]{64}" if name.endswith("_hash") else r"[A-Za-z0-9][A-Za-z0-9_.-]*"
                require(re.fullmatch(pattern, value), name)
        self.validate()

    def validate(self):
        pass

    def to_dict(self):
        return _encode(self)

    def to_json(self):
        return canonical(self.to_dict())

    @classmethod
    def from_dict(cls, obj):
        require(type(obj) is dict and obj.keys() == {f.name for f in fields(cls)},
                "missing or unexpected fields")
        return cls(**{f.name: _decode(f.type, obj[f.name]) for f in fields(cls)})

    @classmethod
    def from_json(cls, raw):
        return cls.from_dict(parse(raw))


@dataclass(frozen=True)
class Instrument(Schema):
    expiry: date
    strike: int
    side: Side
    lot_size: int

    def validate(self):
        require(self.strike > 0 and self.lot_size > 0, "positive strike and lot required")

    @property
    def instrument_id(self):
        return f"NIFTY:{self.expiry}:{self.strike}:{self.side.value}:{self.lot_size}"


@dataclass(frozen=True)
class PositionRef(Schema):
    position_id: str
    instrument: Instrument
    quantity: int

    def validate(self):
        require(self.quantity > 0 and self.quantity % self.instrument.lot_size == 0,
                "positive whole lots required")


@dataclass(frozen=True, kw_only=True)
class Record(Schema):
    schema_version: int
    timestamp: datetime
    available_at: datetime
    candidate_hash: str
    source_hash: str
    reason_codes: tuple[Reason, ...]

    def __post_init__(self):
        super().__post_init__()
        require(self.schema_version == 1, "unsupported schema version")
        require(self.available_at <= self.timestamp, "future input")

    def reasons(self, *allowed):
        require(set(self.reason_codes).issubset(allowed), "incompatible reason codes")

    def active(self, instrument):
        require(self.timestamp.astimezone(IST).date() <= instrument.expiry, "expired instrument")


@dataclass(frozen=True)
class FeatureFrame(Record):
    instrument: Instrument
    observed_at: datetime
    close: float

    def validate(self):
        self.reasons(Reason.OBSERVED)
        self.active(self.instrument)
        require(self.observed_at <= self.available_at and self.close > 0, "invalid observation")


@dataclass(frozen=True)
class Opportunity(Record):
    opportunity_id: str
    instrument: Instrument
    entry: float
    stop: float
    target: float

    def validate(self):
        self.reasons(Reason.PROPOSED)
        self.active(self.instrument)
        require(0 < self.stop < self.entry < self.target, "invalid long proposal")


@dataclass(frozen=True)
class _PositionRecord(Record):
    position: PositionRef

    def check_position(self, expected: PositionRef):
        require(type(expected) is PositionRef and self.position == expected,
                "position identity mismatch")


@dataclass(frozen=True)
class HandoverIntent(_PositionRecord):
    target: Instrument
    expires_at: datetime

    def validate(self):
        self.reasons(Reason.HANDOVER)
        self.active(self.position.instrument)
        self.active(self.target)
        require(self.position.instrument.side != self.target.side and self.timestamp < self.expires_at,
                "expected unexpired opposite intent")


@dataclass(frozen=True)
class _OpportunityRecord(Record):
    opportunity_id: str
    instrument: Instrument

    def check_opportunity(self, proposal: Opportunity):
        require(type(proposal) is Opportunity and proposal.opportunity_id == self.opportunity_id
                and proposal.instrument == self.instrument
                and proposal.candidate_hash == self.candidate_hash
                and proposal.timestamp <= self.available_at, "opportunity identity or time mismatch")


@dataclass(frozen=True)
class RiskDecision(_OpportunityRecord):
    approved: bool
    quantity: int

    def validate(self):
        self.active(self.instrument)
        if self.approved:
            self.reasons(Reason.APPROVED)
            require(self.quantity > 0 and self.quantity % self.instrument.lot_size == 0,
                    "invalid approved quantity")
        else:
            self.reasons(Reason.BUDGET, Reason.COOLDOWN, Reason.MISSING_QUOTE, Reason.STALE_QUOTE)
            require(self.quantity == 0, "veto must have zero quantity")


@dataclass(frozen=True)
class ExecutionEvent(_PositionRecord):
    action: Action
    decision_at: datetime
    price: float

    def validate(self):
        self.reasons(Reason.PAPER_FILL)
        self.active(self.position.instrument)
        require(self.decision_at < self.available_at and self.price > 0, "invalid paper fill")


@dataclass(frozen=True)
class PositionState(_PositionRecord):
    status: Status
    entry: float
    stop: float

    def validate(self):
        if self.status is Status.UNRESOLVED:
            self.reasons(Reason.STALE_QUOTE, Reason.MISSING_QUOTE)
        else:
            self.reasons(Reason(self.status.value))
        if self.status in (Status.OPEN, Status.EXIT_PENDING):
            self.active(self.position.instrument)
        require(self.entry > 0 and self.stop > 0, "invalid position prices")


@dataclass(frozen=True)
class OutcomeLabel(_OpportunityRecord):
    decision_at: datetime
    matured_at: datetime
    net_pnl: float

    def check_opportunity(self, proposal: Opportunity):
        super().check_opportunity(proposal)
        require(proposal.timestamp == self.decision_at, "label decision mismatch")

    def validate(self):
        self.reasons(Reason.MATURED)
        require(self.decision_at < self.matured_at <= self.available_at, "immature label")


@dataclass(frozen=True)
class PatternEvidence(Record):
    pattern_id: str
    instrument: Instrument
    history_available_at: datetime
    samples: int
    probability: float

    def validate(self):
        self.reasons(Reason.EVIDENCE)
        require(self.history_available_at <= self.available_at and self.history_available_at < self.timestamp,
                "history must precede query")
        require(self.samples > 0 and 0 <= self.probability <= 1, "invalid evidence")


@dataclass(frozen=True)
class ExperimentManifest(Record):
    experiment_id: str
    code_hash: str
    data_hash: str
    config_hash: str
    seed: int

    def validate(self):
        self.reasons(Reason.EXPERIMENT)
        require(self.seed >= 0, "negative seed")


@dataclass(frozen=True)
class ReleaseManifest(Record):
    experiment_id: str
    review_hash: str
    rollback_hash: str

    def validate(self):
        self.reasons(Reason.REVIEW_PENDING)
        require(self.rollback_hash != self.candidate_hash, "rollback points to candidate")
