"""Immutable research inputs. Times denote completed minute ends."""
from dataclasses import dataclass
from datetime import datetime, date, time, timedelta, timezone
from math import isfinite
from statistics import pstdev
import re

IST = timezone(timedelta(hours=5, minutes=30))
MINUTE = timedelta(minutes=1)
HORIZONS = (5, 15, 30, 60, 120)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    return type(x) in (int, float) and abs(x) <= 2**53 and isfinite(x)


def local(t):
    check(type(t) is datetime and t.utcoffset() is not None, 'aware timestamp required')
    return t.astimezone(IST)


def digest(s):
    check(type(s) is str and re.fullmatch('[0-9a-f]{64}', s), 'hash')


@dataclass(frozen=True)
class Bar:
    instrument: str
    observed_at: datetime
    available_at: datetime
    close: float
    source_hash: str

    def __post_init__(self):
        t = local(self.observed_at)
        check(not (t.second or t.microsecond) and time(9, 15) < t.time() <= time(15, 30)
              and t <= local(self.available_at), 'observation time')
        check(number(self.close) and self.close > 0, 'close')
        digest(self.source_hash)
        if self.instrument != 'NIFTY':
            name, expiry, strike, side, lot = self.instrument.split(':')
            check(name == 'NIFTY' and side in ('CE', 'PE')
                  and all(re.fullmatch('[1-9][0-9]*', x) for x in (strike, lot))
                  and date.fromisoformat(expiry).isoformat() == expiry
                  and t.date() <= date.fromisoformat(expiry), 'contract')


@dataclass(frozen=True)
class Features:
    bars: tuple[Bar, ...]
    timestamp: datetime
    candidate_hash: str

    def __post_init__(self):
        digest(self.candidate_hash)
        check(type(self.bars) is tuple and len(self.bars) == 6
              and all(type(b) is Bar for b in self.bars), 'six completed bars required')
        t = local(self.timestamp)
        check(self.end <= t < self.end + MINUTE, 'stale or future')
        for i, b in enumerate(self.bars):
            check(b.instrument == self.instrument and local(b.available_at) <= t
                  and local(b.observed_at) == self.end - (5-i)*MINUTE, 'gap or unavailable')
        check(all(number(v) for v in self.vector), 'invalid returns')

    @property
    def end(self):
        return local(self.bars[-1].observed_at)

    @property
    def instrument(self):
        return self.bars[-1].instrument

    @property
    def vector(self):
        return tuple(b.close/a.close - 1 for a, b in zip(self.bars, self.bars[1:]))

    def maturity(self, horizon):
        check(type(horizon) is int and horizon in HORIZONS, 'horizon')
        end = self.end + horizon*MINUTE
        check(end.time() <= time(15, 30), 'cross-session horizon')
        return end


@dataclass(frozen=True)
class Outcome:
    features: Features
    horizon: int
    available_at: datetime
    source_hash: str
    action: str
    event: str
    value: float | None  # fractional spot move or gross INR for a fixed scenario

    def __post_init__(self):
        digest(self.source_hash)
        check(type(self.features) is Features and
              self.features.maturity(self.horizon) <= local(self.available_at), 'immature')
        if self.features.instrument == 'NIFTY':
            check(self.action == 'direction' and self.event == 'move', 'spot only')
            check(number(self.value) and self.value > -1, 'move')
        else:
            check(self.action in ('enter', 'hold', 'exit', 'tighten', 'handover'), 'action')
            if self.event in ('missing', 'ambiguous'):
                check(self.value is None, 'unresolved path')
            else:
                check(self.event in ('target', 'stop', 'neither') and number(self.value),
                      'barrier outcome')


def direction_label(features, future, horizon):
    check(type(future) is Bar and future.instrument == features.instrument == 'NIFTY'
          and local(future.observed_at) == features.maturity(horizon), 'wrong endpoint')
    return Outcome(features, horizon, future.available_at, future.source_hash,
                   'direction', 'move', future.close/features.bars[-1].close - 1)


def classify(row, scale):
    band = scale * pstdev(row.features.vector) * row.horizon**0.5
    return 'up' if row.value > band else 'down' if row.value < -band else 'range'
