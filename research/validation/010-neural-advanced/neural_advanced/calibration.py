"""Three-class scores in up, down, range order."""
from math import log, isfinite
from statistics import fmean


def check(condition, message):
    if not condition:
        raise ValueError(message)


def validate(p):
    check(type(p) is tuple and len(p) == 3 and
          all(type(x) in (float, int) and 0 <= x <= 1 and isfinite(x) for x in p)
          and abs(sum(p)-1) < 1e-10, 'invalid distribution')


def soften(p, temperature):
    validate(p)
    check(temperature in (0.75, 1., 1.5, 2., 4.), 'temperature')
    weights = [x ** (1 / temperature) for x in p]
    return tuple(x / sum(weights) for x in weights)


def scores(samples):
    check(type(samples) is tuple and 0 < len(samples) <= 4096, 'sample count')
    bins = [[] for _ in range(5)]
    brier = loss = 0
    for p, y in samples:
        validate(p)
        check(type(y) is int and 0 <= y < 3, 'class')
        brier += sum((v - (i == y))**2 for i, v in enumerate(p))
        loss -= log(max(p[y], 1e-15))
        bins[min(4, int(max(p)*5))].append((max(p), p.index(max(p)) == y))
    reliability = tuple((i, len(b), fmean(x for x, _ in b), fmean(y for _, y in b))
                        for i, b in enumerate(bins) if b)
    n = len(samples)
    return dict(n=n, brier=brier/n, log_loss=loss/n, reliability=reliability,
                ece=sum(k*abs(c-a) for _, k, c, a in reliability)/n)


def fit_temperature(samples):
    check(type(samples) is tuple and 10 <= len(samples) <= 4096, 'calibration support')
    return min((1., 1.5, 2., 4., .75), key=lambda t: scores(
        tuple((soften(p, t), y) for p, y in samples))['log_loss'])
