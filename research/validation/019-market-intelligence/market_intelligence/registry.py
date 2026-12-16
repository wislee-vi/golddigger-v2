"""Explicit local research permissions. No sources are enabled by default."""
from dataclasses import dataclass
from datetime import datetime, timezone
from re import fullmatch


def identifier(value: str) -> str:
    if type(value) is not str or not fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value):
        raise ValueError("expected a bounded ASCII identifier")
    return value


def utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.utcoffset() is None:
        raise ValueError("expected a timezone-aware datetime")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class Source:
    source_id: str
    entitlement_id: str
    valid_from: datetime
    valid_until: datetime
    research_allowed: bool = False

    def __post_init__(self):
        identifier(self.source_id)
        identifier(self.entitlement_id)
        for name in ("valid_from", "valid_until"):
            object.__setattr__(self, name, utc(getattr(self, name)))
        if self.valid_from >= self.valid_until or type(self.research_allowed) is not bool:
            raise ValueError("invalid entitlement")

    def permits(self, at: datetime) -> bool:
        return self.research_allowed and self.valid_from <= utc(at) < self.valid_until


class SourceRegistry:
    def __init__(self, sources=()):
        self._sources = {}
        for source in sources:
            if type(source) is not Source or source.source_id in self._sources:
                raise ValueError("invalid or duplicate source")
            self._sources[source.source_id] = source

    def require(self, source_id: str, at: datetime) -> Source:
        source = self._sources.get(identifier(source_id))
        if source is None or not source.permits(at):
            raise PermissionError("source unavailable for local research")
        return source
