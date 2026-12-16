"""Point-in-time joins. No conversion from diagnostic candles to openings."""

from core.contracts import IST, require
from learning import Bar, Cache
from neural.evidence import Features
from neural_advanced import Study, decide
from players import golden_hour_window
from replay.adapter import load
from replay.runner import run
from risk import Evidence
from valuation.fair_value import Contract, Snapshot, estimate


def retrospective(directory, instrument_id="NIFTY"):
    report = run(load(directory), instrument_id)
    require(report["executable_replay"]["status"] == "BLOCKED"
            and report["promotion"] is False, "unexpected diagnostic authority")
    return report


def cache_window(store, features):
    cache = Cache(store, data=features.candidate_hash)
    for b in features.bars:
        result = cache.push(Bar(b.instrument, b.observed_at, b.available_at,
                                b.close, b.source_hash), b.available_at)
    return result[0]


def risk_input(signal, supplied):
    """Regime and exceptional verification have no automatic player mapping."""
    q = signal.leg.quote
    if type(supplied) is not Evidence or supplied.monthly_contract != q.instrument:
        return None
    session = golden_hour_window(q.timestamp)
    if (supplied.session != session or supplied.strategy != signal.player
            or supplied.score != signal.score
            or (supplied.exceptional_verified and not signal.exceptional_candidate)):
        return None
    return supplied


def valuation(at, instrument, snapshot):
    if type(snapshot) is not Snapshot or type(snapshot.contract) is not Contract:
        return dict(abstain=True, reason="missing_snapshot")
    c = snapshot.contract
    if (c.expiry.utcoffset() is None or c.symbol != instrument.instrument_id
            or c.expiry.astimezone(IST).date() != instrument.expiry
            or (c.side, c.strike, c.lot) != (instrument.side.value, instrument.strike,
                                             instrument.lot_size)):
        return dict(abstain=True, reason="contract_mismatch")
    return estimate(at, snapshot)


def direction(models, spot, frame, previous):
    if not models or spot is None:
        return None
    require(type(spot) is Features and all(type(m) is Study for m in models)
            and spot.instrument == "NIFTY" and spot.timestamp == frame.at
            and spot.candidate_hash == frame.candidate_hash, "spot mismatch")
    return decide(models, spot, allowed=frame.validated is True, previous=previous)
