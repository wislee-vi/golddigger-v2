"""Provisional grouped score v1. No probability or sizing authority."""
from dataclasses import dataclass
from core.contracts import FeatureFrame, Instrument, Side
from .evidence import Reading, indicators_friend, golden_hour_window


@dataclass(frozen=True)
class Leg:
    quote: FeatureFrame
    readings: tuple[Reading, ...]
    stop: float
    target: float
    listing: Instrument | None = None  # attested monthly, exact match
    liquid: bool = False
    eligible: bool = False
    route: str = ""
    net_expectancy: float | None = None
    tail_loss: float | None = None


@dataclass(frozen=True)
class Signal:
    leg: Leg
    player: str
    groups: tuple[tuple[str, bool | None], ...]
    score: int
    stage: str
    reasons: tuple[str, ...]
    shooting: bool
    exceptional_candidate: bool

    @property
    def side(self):
        return self.leg.quote.instrument.side


def shooting_star(score, support, acceleration, expansion, participation, qualified):
    return bool(qualified and score >= 85 and support >= 4 and acceleration >= .15
                and expansion and participation)


def _evaluate(leg, sign):
    q = leg.quote
    v = indicators_friend(q.timestamp, leg.readings)
    window = golden_hour_window(q.timestamp)
    golden = window == "golden"

    def test(key, predicate):
        return None if v[key] is None else predicate(v[key])

    def aligned(key):
        return test(key, lambda x: x == sign)

    def consensus(*votes):
        known = {x for x in votes if x is not None}
        return next(iter(known)) if len(known) == 1 else None

    structure = consensus(aligned("structure"), aligned("opening_break"))
    proxy = test("proxy_distance", lambda x: sign*x >= 0)
    pressure = aligned("pressure")
    acceleration = test("acceleration", lambda x: sign*x >= .15)
    momentum = consensus(acceleration, aligned("ema9_21"), aligned("trend3"))
    quality = consensus(test("efficiency", lambda x: x >= .35),
                        test("adx", lambda x: x >= 20), aligned("di"), aligned("trend5"))
    premium = aligned("premium")
    room = test("room", lambda x: x >= 1.5)
    volume = test("relative_volume", lambda x: x >= 1)
    safe = consensus(test("exhaustion", lambda x: x != sign),
                     test("rsi", lambda x: x < 75 if sign == 1 else x > 25))
    groups = (("structure", structure, 15), ("spot_typical_time_proxy", proxy, 15),
              ("pressure", pressure, 15), ("momentum", momentum, 10),
              ("premium", premium, 10), ("quality", quality, 10),
              ("not_exhausted", safe, 5), ("participation", volume, 5),
              ("regime", aligned("regime"), 5), ("room", room, 5))
    score = sum(w for _, ok, w in groups if ok is True) + 5*golden
    support = sum(ok is True for _, ok, _ in groups)
    early = "accumulation" if sign == 1 else "distribution"
    routes = {early, "continuation", "expansion"}
    if sign == -1:
        routes.update(("failed_recovery", "support_break", "proxy_rejection"))
    exhausted = v["exhaustion"] == sign or bool(test(
        "rsi", lambda x: x >= 75 if sign == 1 else x <= 25))
    conflict = any(v[f"trend{n}"] == -sign for n in (15, 30, 60))
    stage = ("exhaustion" if exhausted else "range" if v["regime"] == 0 else
             "uncertain" if structure is None or pressure is None else
             "transition" if conflict else "strong" if score >= 85 else
             "emerging" if score >= 65 else "weak")
    checks = {
        "window": window in ("golden", "caution"),
        "ineligible": leg.eligible is True and leg.route in routes,
        "setup": structure and pressure and (momentum or proxy),
        "premium": premium, "room": room,
        "chase": test("move", lambda x: x <= 4),
        "regime": aligned("regime") and not exhausted,
        "conflict": not conflict or (aligned("trend3") and aligned("trend5")
                                      and aligned("proxy_transition")),
        "score": score >= (75 if golden else 85),
    }
    reasons = tuple(k for k, ok in checks.items() if not ok)
    star = shooting_star(score, support, sign*v["acceleration"] if acceleration else 0,
                         aligned("expansion"), volume, not reasons)
    return Signal(leg, "Big Bull" if sign == 1 else "Big Bear",
                  tuple((k, ok) for k, ok, _ in groups), score, stage, reasons,
                  star, bool(star and score >= 90 and quality and proxy))


def big_bull(leg):
    if leg.quote.instrument.side != Side.CE:
        raise ValueError("CE required")
    return _evaluate(leg, 1)


def big_bear(leg):
    if leg.quote.instrument.side != Side.PE:
        raise ValueError("PE required")
    return _evaluate(leg, -1)
