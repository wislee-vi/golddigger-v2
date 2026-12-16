"""Review queue for development evidence only."""
from .store import digest, fingerprint, require, stamp


def propose(store, at, baseline, factor, value, evidence_hash, *, split):
    require(split == 'development', 'development only')
    require(set(baseline) == {'neighbors','radius','scale','kernel'} and factor in baseline,
            'single research factor')
    challenger = dict(baseline)
    challenger[factor] = value
    for config in (baseline, challenger):
        n = config['neighbors']
        require(type(n) is int and 10 <= n <= 128 and config['kernel'] in ('euclidean','fidelity'),
                'model bounds')
        for name in ('radius','scale'):
            x = config[name]
            require(type(x) in (float,int) and 0 < x <= 10, 'model bounds')
    require(baseline != challenger, 'unchanged')
    for name in ('radius','scale'):
        challenger[name] = float(challenger[name])
    return store._append('proposal', fingerprint(challenger), stamp(at),
                         dict(baseline=baseline, challenger=challenger, factor=factor,
                              evidence=digest(evidence_hash), status='review_pending'))
