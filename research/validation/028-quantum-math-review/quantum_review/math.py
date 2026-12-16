"""Bounded, deterministic CPU comparisons. All inputs are synthetic."""
from math import atan, ceil, cos, exp, fsum, prod, sin


def _batch(values, cap):
    if type(values) not in (list, tuple) or not 1 <= len(values) <= cap:
        raise ValueError("expected a nonempty bounded list or tuple")
    return values


def _number(x):
    if type(x) not in (int, float) or not -1e6 <= x <= 1e6:
        raise ValueError("invalid or out-of-range scalar")
    return float(x)


def _angles(row):
    if len(_batch(row, 5)) != 5:
        raise ValueError("five fractional returns required")
    return tuple(atan(10000 * _number(x)) for x in row)


def statevector(row):
    """Simulate five independent Ry(2 theta) rotations on |00000>."""
    state = (1.0,)
    for angle in _angles(row):
        state = tuple(a * b for a in state for b in (cos(angle), sin(angle)))
    return state


def fidelity(x, y):
    return prod(cos(a - b) ** 2 for a, b in zip(_angles(x), _angles(y)))


def rbf(x, y):
    return exp(-fsum((a - b) ** 2 for a, b in zip(_angles(x), _angles(y))))


def votes(rows, query, kernel=fidelity):
    """Laplace-smoothed votes in up, down, range order."""
    if kernel not in (fidelity, rbf):
        raise ValueError("unsupported kernel")
    weights = [1., 1., 1.]
    for row, label in _batch(rows, 128):
        if type(label) is not int or label not in range(3):
            raise ValueError("invalid class")
        weights[label] += kernel(row, query)
    return tuple(w / sum(weights) for w in weights)


def optimize(scores):
    """Maximize one eligible net score or take zero (flat). Integer ticks."""
    _batch(scores, 12)
    if any(type(s) is not int or abs(s) > 10**6 for s in scores):
        raise ValueError("bounded integer ticks required")
    values = (0, *scores)
    penalty = 1 + sum(map(abs, values))

    def energy(mask):
        reward = sum(s for i, s in enumerate(values) if mask & (1 << i))
        return penalty * (mask.bit_count() - 1) ** 2 - reward

    exact = max(range(len(values)), key=values.__getitem__)
    masks = range(1 << len(values))
    global_mask = min(masks, key=energy)
    # First improvement, starting empty and scanning candidates before flat.
    mask = 0
    for _ in range(32):
        for i in (*range(1, len(values)), 0):
            trial = mask ^ (1 << i)
            if energy(trial) < energy(mask):
                mask = trial
                break
        else:
            break
    if mask.bit_count() != 1 or global_mask.bit_count() != 1:
        raise ArithmeticError("infeasible solution")
    local = mask.bit_length() - 1
    return dict(exact=exact, qubo=global_mask.bit_length() - 1, local=local,
                gap=values[exact] - values[local], masks=len(masks))


def downside(gross, cost, risk, tail=.05):
    """Equal-weight synthetic session outcomes, with loss tails in R."""
    cost, risk, tail = map(_number, (cost, risk, tail))
    if cost < 0 or risk < 1e-6 or not 1e-6 <= tail <= 1:
        raise ValueError("invalid cost, risk or tail mass")
    losses = sorted(((cost - _number(x)) / risk for x in _batch(gross, 256)),
                    reverse=True)
    n = len(losses)
    mass = tail * n
    k = ceil(mass) - 1
    mean = -fsum(losses) / n
    return dict(mean_r=mean, variance=fsum((x + mean)**2 for x in losses) / n,
                p_loss=sum(x > 0 for x in losses) / n, var=losses[k],
                cvar=(fsum(losses[:k]) + (mass - k) * losses[k]) / mass,
                abstain=n < 10 or mean <= 0 or losses[0] >= 0)
