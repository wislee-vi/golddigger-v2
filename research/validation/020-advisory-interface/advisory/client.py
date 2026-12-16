"""In-process verification only. No provider or execution adapters."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .schemas import Fact, Invalid, Proposal
from .verifier import verify


@dataclass(frozen=True)
class Decision:
    status: str
    reason: str
    snapshot_id: str | None = None
    facts: tuple[Fact, ...] = ()
    proposals: tuple[Proposal, ...] = ()
    review_only: bool = field(default=True, init=False)
    execution_allowed: bool = field(default=False, init=False)
    auto_promote: bool = field(default=False, init=False)
    origin: str = field(default="local_verification", init=False)


@dataclass(frozen=True)
class AuditEntry:
    timestamp: datetime
    decision: Decision


class AdvisoryClient:
    def __init__(self, *, enabled=False):
        if type(enabled) is not bool:
            raise TypeError("enabled must be a boolean")
        self._enabled = enabled
        self._audit = []

    @property
    def enabled(self):
        return self._enabled

    @property
    def audit_log(self):
        return tuple(self._audit)

    def advise(self, snapshot=None, candidate=None):
        if not self.enabled:
            decision = Decision("disabled", "disabled_by_default")
        else:
            try:
                scope, facts, proposals = verify(snapshot, candidate)
            except Invalid as error:
                decision = Decision("abstained", str(error))
            else:
                decision = Decision("review_only", "verified", scope, facts, proposals)
        self._audit.append(AuditEntry(datetime.now(timezone.utc), decision))
        return decision
