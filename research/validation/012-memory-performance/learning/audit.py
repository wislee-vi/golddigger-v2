"""Decision-time evidence only. Counterfactual results belong in labels."""
from .store import digest, require, stamp, token


def record(store, event_id, at, instrument, candidate_hash, feature_key, decision,
           reason, eligible):
    require(decision in ('captured','delayed','rejected','missed','abstain'), 'decision')
    require(type(eligible) is bool, 'counterfactual eligibility')
    return store._append('audit', token(event_id), stamp(at), dict(
        instrument=token(instrument), candidate=digest(candidate_hash), feature=digest(feature_key),
        decision=decision, reason=token(reason), eligible=eligible))
