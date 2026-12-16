"""Single-owner, in-memory review queue. No apply operation."""
from dataclasses import dataclass, replace
from datetime import date

from .evidence import check, digest, local
from .model import Model


@dataclass(frozen=True)
class Proposal:
    day: date
    baseline: Model
    challenger: Model
    factor: str
    evidence_hash: str
    status: str = 'review_pending'


class Queue:
    def __init__(self):
        self._entries = []

    @property
    def entries(self):
        return tuple(self._entries)

    def propose(self, timestamp, baseline, factor, value, evidence_hash):
        day = local(timestamp).date()
        check(not self._entries or day >= self._entries[-1].day, 'backdated proposal')
        digest(evidence_hash)
        check(type(baseline) is Model and factor in ('neighbors', 'scale', 'kernel', 'radius'),
              'research factor only')
        candidate = replace(baseline, **{factor: value})
        check(candidate != baseline and all(p.challenger != candidate for p in self._entries),
              'duplicate')
        check(len(self._entries) < 1024 and sum(p.day == day for p in self._entries) < 3,
              'proposal budget')
        item = Proposal(day, baseline, candidate, factor, evidence_hash)
        self._entries.append(item)
        return item
