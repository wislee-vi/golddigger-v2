"""Exchange calendar supplied by caller. Minute timestamps denote end times."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean, median, pstdev

from . import aware, finite, reject

MINUTE = timedelta(minutes=1)
WIDTH = {"1m":1, "3m":3, "5m":5, "15m":15, "30m":30, "60m":60, "4h":240}


@dataclass(frozen=True)
class Candle:
    end: datetime
    available: datetime
    close: float
    closed: bool = True


def schedule(sessions):
    """Ordered complete trading sessions, including the rest of the current week."""
    windows = {key: [] for key in (*WIDTH, "daily", "weekly")}
    weeks = {}
    previous = None
    for start, end in sessions:
        if not (aware(start) and aware(end) and start < end
                and not (end-start) % MINUTE and (previous is None or start >= previous)):
            raise ValueError("invalid calendar")
        previous = end
        windows["daily"].append((start, end))
        weeks.setdefault(start.isocalendar()[:2], []).append((start, end))
        for key, n in WIDTH.items():
            left = start
            while left+n*MINUTE <= end:
                windows[key].append((left, left+n*MINUTE))
                left += n*MINUTE
    windows["weekly"] = list(weeks.values())
    return windows


def features(at, candles, windows):
    index = {}
    for row in candles:
        if (aware(at) and aware(row.end) and aware(row.available)
                and row.end <= row.available <= at and row.closed is True):
            index[row.end] = row.close if row.end not in index else None
    out = {}
    for key, groups in windows.items():
        last, partial = None, False
        for group in groups:
            spans = group if isinstance(group, list) else [group]
            if not aware(at):
                break
            if spans[-1][1] <= at:
                last = spans
            elif spans[0][0] < at:
                partial = True
        # A short session-end remainder cannot form a comparable full bar.
        if key in WIDTH and aware(at):
            for start, end in windows.get("daily", ()):
                if start < at <= end:
                    width = WIDTH[key]*MINUTE
                    partial |= at > end - (end-start) % width
        status = {"partial": partial}
        out[key] = status | reject("incomplete_history")
        if not last:
            continue
        prices = [index.get(a+i*MINUTE) for a,b in last
                  for i in range(1, (b-a)//MINUTE+1)]
        if not prices or not finite(*prices) or min(prices) <= 0:
            continue
        scale = pstdev(prices)
        out[key] = status | dict(abstain=False, end=last[-1][1], close=prices[-1],
            spot_twap=fmean(prices), change=prices[-1]/prices[0]-1,
            residual_z=(prices[-1]-median(prices))/scale if scale else None,
            relative_equilibrium=(min(prices), median(prices), max(prices))
            if scale and len(prices) >= 3 else None)
    return out
