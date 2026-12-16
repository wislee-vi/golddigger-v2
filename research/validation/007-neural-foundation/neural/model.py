"""Exact session analogs and bounded empirical scenario summaries."""
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from math import ceil, cos, atan, prod, dist, sqrt
from random import Random
from statistics import fmean, pvariance

from .evidence import Features, Outcome, check, classify, local, number


@dataclass(frozen=True)
class Model:
    neighbors: int = 32
    minimum: int = 10
    radius: float = 0.02
    scale: float = 1.0
    kernel: str = 'euclidean'
    seed: int = 0

    def __post_init__(self):
        check(type(self.minimum) is type(self.neighbors) is int
              and 3 <= self.minimum <= self.neighbors <= 128, 'support')
        check(all(number(x) and 0 < x <= 10 for x in (self.radius, self.scale))
              and self.kernel in ('euclidean', 'fidelity')
              and type(self.seed) is int and 0 <= self.seed < 2**32, 'configuration')

    def distance(self, a, b):
        if self.kernel == 'euclidean':
            return dist(a, b)
        # Classical overlap of five normalized two-component vectors.
        overlap = prod(cos(atan(x) - atan(y))**2 for x, y in zip(a, b))
        return sqrt(max(0, 1-overlap))


@dataclass(frozen=True)
class Memory:
    rows: tuple[Outcome, ...]
    model: Model = Model()

    def __post_init__(self):
        check(type(self.model) is Model and type(self.rows) is tuple
              and len(self.rows) <= 4096, 'memory bound')
        seen = set()
        for r in self.rows:
            check(type(r) is Outcome, 'outcome required')
            f = r.features
            key = (f.instrument, f.end, f.candidate_hash, r.action, r.horizon)
            check(key not in seen, 'duplicate or conflicting label')
            seen.add(key)

    def estimate(self, query, horizon, action='direction', *, cost=None, risk=None):
        check(type(query) is Features, 'features required')
        expiry = query.maturity(horizon)
        spot = query.instrument == 'NIFTY'
        if spot and cost is None:
            cost = 0
        check(number(cost) and cost >= 0, 'cost')
        if spot:
            check(action == 'direction' and cost == 0 and risk is None, 'direction only')
        else:
            check(action in ('enter', 'hold', 'exit', 'tighten', 'handover')
                  and number(risk) and risk >= 1e-9, 'scenario needs fixed risk')
        m = self.model
        best = {}
        excluded = dict(missing=0, ambiguous=0, distant=0, stale=0)
        vector = query.vector
        for row in self.rows:
            f = row.features
            day = f.end.date()
            if (row.action != action or row.horizon != horizon or
                    f.instrument != query.instrument or f.candidate_hash != query.candidate_hash
                    or day >= query.end.date() or local(row.available_at) >= local(query.timestamp)):
                continue
            if query.end.date() - day > timedelta(days=90):
                excluded['stale'] += 1
                continue
            d = m.distance(vector, f.vector)
            if d > m.radius:
                excluded['distant'] += 1
                continue
            if row.event in ('missing', 'ambiguous'):
                excluded[row.event] += 1
                continue
            rank = (d, f.end)
            if day not in best or rank < best[day][0]:
                best[day] = (rank, row)
        selected = sorted(best.values(), key=lambda item: item[0])[:m.neighbors]
        rows = tuple(row for _, row in selected)
        n = len(rows)
        result = dict(action=action, horizon=horizon, expires=expiry, query=query,
                      model=m, sessions=n, excluded=excluded, abstain=True,
                      distances=tuple(rank[0] for rank, _ in selected),
                      evidence=rows, probabilities=None)
        result['scenario_id'] = sha256(repr(('v1', query, horizon, action, cost, risk,
                                             m, rows, excluded)).encode()).hexdigest()
        if not n and (excluded['missing'] or excluded['ambiguous']):
            return dict(result, reason='unresolved_paths')
        if not n and excluded['stale'] and not excluded['distant']:
            return dict(result, reason='stale_history')
        if n < m.minimum:
            result['reason'] = 'out_of_distribution' if not n and excluded['distant'] else 'low_support'
            return result
        if query.end.date() - max(r.features.end.date() for r in rows) > timedelta(days=14):
            return dict(result, reason='stale_history')
        classes = ('up', 'down', 'range') if spot else ('target', 'stop', 'neither')
        labels = [classify(r, m.scale) if spot else r.event for r in rows]
        probabilities = {k: labels.count(k)/n for k in classes}
        values = sorted(r.value - cost for r in rows)
        mean = fmean(values)
        rng = Random(m.seed)
        means = sorted(fmean(rng.choices(values, k=n)) for _ in range(256))
        # Marginal Wilson intervals, descriptive only after neighbor selection.
        z = 1.96
        intervals = {}
        for label, p in probabilities.items():
            center = (p + z*z/(2*n))/(1 + z*z/n)
            half = z*sqrt(p*(1-p)/n + z*z/(4*n*n))/(1 + z*z/n)
            intervals[label] = (max(0, center-half), min(1, center+half))
        result.update(probabilities=probabilities, intervals=intervals, expected=mean,
                      variance=pvariance(values), mean_interval=(means[6], means[-7]),
                      quantiles=tuple(values[ceil(n*p)-1] for p in (.05, .5, .95)),
                      uncertainty=1-max(probabilities.values()), reason='empirical', abstain=False)
        if spot:
            result['bias'] = probabilities['up'] - probabilities['down']
        else:
            tail = .05*n
            whole = int(tail)
            result.update(cost=cost, risk=risk, expected_r=mean/risk,
                          downside=sum(x < 0 for x in values)/n,
                          var95=-values[ceil(tail)-1],
                          cvar95=-(sum(values[:whole]) + (tail-whole)*values[whole])/tail)
            if means[6] <= 0:
                result.update(abstain=True, reason='nonpositive_lower_bound')
        if excluded['missing'] or excluded['ambiguous']:
            result.update(abstain=True, reason='unresolved_paths')
        elif max(probabilities.values()) <= .5 and spot:
            result.update(abstain=True, reason='uncertain_direction')
        return result


def compare(memory, horizon, alternatives, *, position=None):
    """Caller supplies only independently qualified scenarios and explicit veto status."""
    check(type(alternatives) is tuple and len(alternatives) <= 5, 'alternative bound')
    results = {'flat': 0} if position is None else {}
    context = None
    for query, action, allowed, cost, risk in alternatives:
        check(type(query) is Features and query.instrument != 'NIFTY', 'option required')
        if context is None:
            context = (query.timestamp, query.candidate_hash)
        check(context == (query.timestamp, query.candidate_hash), 'mixed context')
        key = (query.instrument, action)
        check(key not in results and type(allowed) is bool, 'duplicate or invalid veto')
        feasible = (action == 'enter' if position is None else
                    position == query.instrument and action in ('hold', 'exit', 'tighten', 'handover'))
        results[key] = (memory.estimate(query, horizon, action, cost=cost, risk=risk)
                        if feasible and allowed else dict(abstain=True, reason='veto'))
    return results
