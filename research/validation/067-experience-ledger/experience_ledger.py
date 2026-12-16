"""Bounded durable L1 research feedback. No promotion or decision authority."""
import json,math,hashlib
from collections import defaultdict
from neural_fabric import Journal
from neural_fabric.journal import utc
from tiered import digest,archived_days
from feedback import run

def materialize(journal,days=None):
    return run(archived_days() if days is None else days,journal)

def review(journal,as_of):
    predictions={}; outcomes={}; metrics=defaultdict(lambda: {'n':0,'logloss':0.,'brier':0.,'correct':0})
    for e in journal.replay(as_of):
        if e['source'] not in ('L1_proxy','L1_feedback'):continue
        p=e['payload']
        if e['mode']!='retrospective' or p.get('decision_authority') is not False or p.get('authenticated_labels') is not False or p.get('shadow_only') is not True:
            raise ValueError('evidence boundary')
        if e['source']=='L1_proxy':
            if e['kind']!='intelligence' or p.get('tier')!='L1':raise ValueError('prediction classification')
            predictions[e['event_id']]=e
        else:
            if e['kind']!='outcome' or p.get('net_return') is not None:raise ValueError('outcome classification')
            key=p['prediction_id']
            if key in outcomes:raise ValueError('duplicate outcome')
            outcomes[key]=e
    for key,e in outcomes.items():
        pred=predictions.get(key); p=e['payload']
        if pred is None:raise ValueError('orphan outcome')
        a=pred['payload']; raw=json.dumps(pred,sort_keys=True,separators=(',',':'),allow_nan=False)
        if p['prediction_sha256']!=digest(raw) or p['fit_sha256']!=a['fit_sha256'] or p['task']!=a['task'] or p['horizon']!=a['horizon']:raise ValueError('lineage')
        from datetime import datetime,timedelta
        if datetime.fromisoformat(e['occurred'])!=datetime.fromisoformat(pred['occurred'])+timedelta(minutes=a['horizon']) or utc(e['received'])<utc(pred['received']):raise ValueError('maturity')
        y=p['class']
        if type(y) is not int or not 0<=y<len(a['classes']):raise ValueError('label')
        for name,prob in a['probabilities'].items():
            if len(prob)!=len(a['classes']) or not all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=1 for v in prob) or abs(sum(prob)-1)>1e-9:raise ValueError('probabilities')
            m=metrics[(a['task'],a['horizon'],a['fit_sha256'],name)]
            m['n']+=1;m['correct']+=int(max(range(len(prob)),key=lambda k:prob[k])==y);m['logloss']-=math.log(max(prob[y],1e-15));m['brier']+=sum((v-(i==y))**2 for i,v in enumerate(prob))
    result={}
    for k,m in metrics.items():
        result[':'.join(map(str,k))]={**m,'logloss':m['logloss']/m['n'],'brier':m['brier']/m['n']}
    return {'predictions':len(predictions),'matured':len(outcomes),'pending':len(set(predictions)-set(outcomes)),'metrics':result,'review_only':True,'decision_authority':False,'promotion':False}
