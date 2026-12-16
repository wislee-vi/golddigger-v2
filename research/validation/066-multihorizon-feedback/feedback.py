"""Retrospective multi-horizon research; no orders, live predictions or promotion."""
import math, statistics
from datetime import datetime
from tiered import archived_days,fit,feature,digest,HORIZONS,prediction_event
from neural_fabric import Event
from causal_shadow import stamp

def boundary(date,minute):
    return int(datetime.fromisoformat(date+'T09:15:00+05:30').timestamp())+(minute+1)*60

def qualified(day,i,task):
    if i<5 or not all(k in day for k in range(i-5,i+1)):return False
    if task=='direction':return True
    sigma=statistics.pstdev(day[k]/day[k-1]-1 for k in range(i-4,i+1))
    return abs(day[i]/day[i-5]-1)>sigma*math.sqrt(5)

def outcome(model,date,i,day,asof,prediction):
    h=model.horizon
    if date not in model.evaluation_dates or i+h>=375 or not qualified(day,i,model.task):
        raise ValueError('ineligible outcome')
    maturity=boundary(date,i+h)
    if type(asof) is not int or asof<maturity:
        raise ValueError('immature outcome')
    if not all(k in day for k in range(i+h+1)):
        raise ValueError('missing outcome path')
    prefix={k:day[k] for k in range(i+1)}
    expected=prediction_event(model,date,i,prefix,boundary(date,i),prediction.event_id)
    if expected.canonical()!=prediction.canonical():
        raise ValueError('prediction or prefix mismatch')
    sigma=statistics.pstdev(day[k]/day[k-1]-1 for k in range(i-4,i+1))
    delta=day[i+h]/day[i]-1; band=sigma*math.sqrt(h)
    y=0 if delta>band else 1 if delta<-band else 2
    if model.task=='reversal':
        past=day[i]/day[i-5]-1
        y=int((past>0 and y==1) or (past<0 and y==0))
    return Event(prediction.event_id+':outcome','outcome','L1_feedback',stamp(maturity),stamp(asof),digest([prediction.canonical(),date,i,h,delta,y]),'retrospective',{
      'prediction_id':prediction.event_id,'prediction_sha256':digest(prediction.canonical()),
      'fit_sha256':model.fit_sha256,'task':model.task,'horizon':h,'class':y,
      'net_return':None,'underlying_return':delta,'authenticated_labels':False,
      'decision_authority':False,'shadow_only':True})

def run(days,journal=None):
    # Materialize prediction first. Evaluation outcome is only read after prediction creation.
    report={'tier':'L1','independent_holdout':False,'decision_authority':False,'results':{},'blocked':{}}
    for h in HORIZONS:
        for task in ('direction','reversal'):
            key=f'{task}:{h}'
            try:model=fit(days,h,task)
            except ValueError as e:
                report['blocked'][key]=str(e);continue
            stats={n:{'n':0,'correct':0,'logloss':0.,'brier':0.,'accepted':0,'directional':0} for n in ('classical','fidelity')}
            for date in model.evaluation_dates:
                day=days[date]
                for i in range(5,375-h,h):
                    if not qualified(day,i,task):continue
                    prefix={k:day[k] for k in range(i+1)}
                    p=prediction_event(model,date,i,prefix,boundary(date,i),f'L1:{key}:{date}:{i}')
                    if journal is not None:journal.append(p)
                    o=outcome(model,date,i,day,boundary(date,i+h),p)
                    if journal is not None:journal.append(o)
                    y=o.payload['class']
                    for n,prob in p.payload['probabilities'].items():
                        m=stats[n]; m['n']+=1; pred=max(range(len(prob)),key=lambda k:prob[k])
                        m['correct']+=int(pred==y);m['logloss']-=math.log(max(prob[y],1e-15))
                        m['brier']+=sum((v-(k==y))**2 for k,v in enumerate(prob))
                        m['accepted']+=int(max(prob)>=.6)
                        m['directional']+=int(task=='direction' and pred!=2 and max(prob)>=.6)
            for m in stats.values():
                if m['n']:
                    for n in ('logloss','brier'):m[n]/=m['n']
            report['results'][key]={'training_sessions':len(model.training_dates),'calibration_sessions':len(model.calibration_dates),'evaluation_sessions':len(model.evaluation_dates),'fit_sha256':model.fit_sha256,'metrics':stats}
    return report
