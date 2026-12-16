"""Retrospective same-horizon ensemble, never an execution signal."""
from dataclasses import dataclass
from math import log
from tiered import archived_days, fit, examples, digest
from predictive_validation import study as s
from neural_advanced.calibration import fit_temperature,soften,scores,validate
@dataclass(frozen=True)
class Fusion:
    model: object
    temperature: float
    weight: float
    fusion_sha256: str
    def predict(self,date,x):
        p=self.model.predict(date,x)
        return soften(mix(p,self.weight),self.temperature)
def mix(p,w):
    a,b=tuple(p['classical']),tuple(p['fidelity']);validate(a);validate(b)
    if w not in (0.,.25,.5,.75,1.):raise ValueError('weight')
    return tuple(w*x+(1-w)*y for x,y in zip(a,b))
def fit_fusion(days,h):
    m=fit(days,h); cal=examples(days,m.calibration_dates,h,'direction')
    if len(cal)<20:raise ValueError('insufficient calibration')
    rows=[({n:s.soften(f(m.transform(x)),t) for (n,f),t in zip(m.models,m.temperatures)},y) for _,_,x,y in cal]
    # Fixed equal blend, temperature fitted on pre-evaluation calibration only.
    # No search over weights or evaluation labels.
    w=.5; t=fit_temperature(tuple((mix(p,w),y) for p,y in rows))
    return Fusion(m,t,w,digest([m.fit_sha256,w,t,'fusion-v1']))
def evaluate(f,days):
    groups={k:[] for k in ('classical','fidelity','fusion')}
    for day,i,x,y in examples(days,f.model.evaluation_dates,f.model.horizon,'direction'):
        p=f.model.predict(day,x)
        for n in ('classical','fidelity'):groups[n].append((tuple(p[n]),y))
        groups['fusion'].append((f.predict(day,x),y))
    return {'horizon':f.model.horizon,'fit_sha256':f.fusion_sha256,'evaluation_sessions':len(f.model.evaluation_dates),'scores':{k:scores(tuple(v)) for k,v in groups.items()},'independent_holdout':False,'decision_authority':False,'promotion':False}
