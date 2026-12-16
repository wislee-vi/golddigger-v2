"""Reconcile an exhausted synthetic replay before either coordinator commits."""
from dataclasses import replace

from core import contracts as c
from hardening import Coordinator as Hardened
from integration.runner import digest
from unified import Coordinator as Unified


def freeze_cutoff(book, ref, at, source_hash):
    """Record the absence of a next quote at the current book boundary.

    This is a status event ordered after the fill or last completed mark.
    A later missing observation still belongs to LittleRat.observe.
    """
    holding = book.position
    c.require(holding and not book.pending and holding.state.position == ref
              and holding.state.candidate_hash == book.candidate
              and at == book.last == holding.state.timestamp
              and holding.state.available_at <= at, "unmatched cutoff")
    state = holding.state
    if state.status is c.Status.UNRESOLVED:
        c.require(state.source_hash == source_hash and not book.mark_valid
                  and state.reason_codes == (c.Reason.MISSING_QUOTE,),
                  "conflicting freeze")
        return state
    c.require(state.status is c.Status.OPEN and not holding.breached_plan,
              "cutoff requires open exposure")
    # Construct both frozen records before committing. PositionState validates
    # provenance and reasons. Neither price nor equity is observed here.
    frozen = replace(state, timestamp=at, available_at=at, source_hash=source_hash,
                     status=c.Status.UNRESOLVED, reason_codes=(c.Reason.MISSING_QUOTE,))
    book.position = replace(holding, state=frozen)
    book.mark_valid = False
    return frozen


class _Reconcile:
    def _execute(self, p, decision, openings, until):
        result = super()._execute(p, decision, openings, until)
        if result.reason != "unresolved":
            return result
        book, engine = self.book, self.engine
        entry, = result.events
        c.require(engine.blocked and self.state.unresolved and self.state.opened == entry
                  and result.net is None and book.position
                  and book.position.state.position == entry.position
                  and entry.timestamp <= engine.clock == book.last <= until,
                  "unmatched unresolved result")
        prior = book.position.state
        if prior.status is c.Status.OPEN:
            source = digest(["cutoff-v1", book.candidate, p.opportunity_id,
                             entry.source_hash, prior.source_hash,
                             engine.clock.isoformat(), until.isoformat()])
            freeze_cutoff(book, entry.position, engine.clock, source)
        # Preserve the original WP04 observation and its source on data gaps.
        c.require(book.position.state.status is c.Status.UNRESOLVED
                  and not book.mark_valid, "unreconciled exposure")
        return result


class UnifiedCoordinator(_Reconcile, Unified):
    """017 with settlement delegated to staged 008."""


class HardenedCoordinator(_Reconcile, Hardened):
    """021 with the same transition on first execution and journal replay."""
