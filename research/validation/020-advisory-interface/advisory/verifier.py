"""Verify a candidate against an independently supplied local snapshot."""
from .schemas import (
    MAX_CLAIMS, MAX_FACTS, Invalid, facts, identifier, proposals, record, sanitize_text,
)


def verify(snapshot, candidate):
    source = record(snapshot, "snapshot_id", "facts", "untrusted_text")
    scope = identifier(source["snapshot_id"])
    sanitize_text(source["untrusted_text"])  # Quarantine even normalized prose.
    trusted = facts(source["facts"], MAX_FACTS)
    if candidate is None:
        raise Invalid("no_candidate")
    data = record(candidate, "snapshot_id", "abstain", "claims", "proposals")
    if identifier(data["snapshot_id"]) != scope:
        raise Invalid("snapshot_mismatch")
    if type(data["abstain"]) is not bool:
        raise Invalid("invalid_abstention")
    claims = facts(data["claims"], MAX_CLAIMS)
    suggestions = proposals(data["proposals"])
    if data["abstain"]:
        raise Invalid("conflicting_abstention" if claims or suggestions else "candidate_abstained")
    if not claims or not suggestions:
        raise Invalid("insufficient_support")
    for key, claim in claims.items():
        original = trusted.get(key)
        if original != claim or type(original.value) is not type(claim.value):
            raise Invalid("unsupported_claim")
    if {key for p in suggestions for key in p.fact_ids} != set(claims):
        raise Invalid("unlinked_evidence")
    return scope, tuple(trusted[key] for key in sorted(claims)), suggestions
