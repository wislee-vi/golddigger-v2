"""In-memory evidence for a single comparable assertion per event key."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from .registry import SourceRegistry, identifier, utc


@dataclass(frozen=True, slots=True)
class Record:
    event_id: str
    source_id: str
    record_id: str
    published_at: datetime
    observed_at: datetime
    fact: str
    revised_at: datetime | None = None
    inference: str | None = None

    def __post_init__(self):
        for key in (self.event_id, self.source_id, self.record_id):
            identifier(key)
        for name in ("published_at", "observed_at", "revised_at"):
            if name == "revised_at" and self.revised_at is None:
                continue
            object.__setattr__(self, name, utc(getattr(self, name)))
        if not self.published_at <= self.version_at <= self.observed_at:
            raise ValueError("expected publication <= version <= observation")
        for value in (self.fact,) if self.inference is None else (self.fact, self.inference):
            if type(value) is not str or not value.strip() or len(value) > 8192:
                raise ValueError("expected bounded nonblank text")

    @property
    def version_at(self) -> datetime:
        return self.revised_at or self.published_at


@dataclass(frozen=True, slots=True)
class Evidence:
    record: Record
    entitlement_id: str


@dataclass(frozen=True, slots=True)
class Result:
    as_of: datetime
    fact: str | None
    abstention: str | None
    evidence: tuple[Evidence, ...] = ()


class EventStore:
    def __init__(self, registry: SourceRegistry):
        self._registry = registry
        self._events = {}
        self._identities = {}

    def ingest(self, record: Record) -> bool:
        """Return whether this adds a version or advances its first known time."""
        if type(record) is not Record:
            raise TypeError("expected Record")
        self._registry.require(record.source_id, record.observed_at)
        identity = (record.source_id, record.record_id)
        origin = (record.event_id, record.published_at)
        if self._identities.setdefault(identity, origin) != origin:
            raise ValueError("record identity changed event or publication")
        versions = self._events.setdefault(record.event_id, {})
        # Exclude receipt time from replay identity. Retain contradictory payloads.
        key = (identity, record.revised_at, record.fact, record.inference)
        previous = versions.get(key)
        if previous is not None and previous.observed_at <= record.observed_at:
            return False
        versions[key] = record
        return True

    def retrieve(self, event_id: str, *, as_of: datetime, max_age: timedelta) -> Result:
        """Compare latest visible versions of each source document."""
        cutoff = utc(as_of)
        if type(max_age) is not timedelta or max_age < timedelta(0):
            raise ValueError("expected nonnegative max_age")
        latest = {}
        for record in self._events.get(identifier(event_id), {}).values():
            if record.observed_at > cutoff:
                continue
            try:
                source = self._registry.require(record.source_id, cutoff)
            except PermissionError:
                continue
            identity = (record.source_id, record.record_id)
            group = latest.get(identity)
            if not group or record.version_at > group[0].record.version_at:
                group = latest[identity] = []
            if not group or record.version_at == group[0].record.version_at:
                group.append(Evidence(record, source.entitlement_id))

        if not latest:
            return Result(cutoff, None, "no_evidence")
        fresh = tuple(
            item for identity in sorted(latest)
            for item in sorted(latest[identity], key=lambda e: (
                e.record.fact, e.record.inference or "", e.record.observed_at,
                e.record.revised_at is not None))
            if cutoff - item.record.version_at <= max_age
        )
        if not fresh:
            return Result(cutoff, None, "stale")
        facts = {item.record.fact for item in fresh}
        if len(facts) != 1:
            return Result(cutoff, None, "conflict", fresh)
        return Result(cutoff, facts.pop(), None, fresh)
