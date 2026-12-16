"""Local retrospective intelligence-to-decision contract, with no execution authority."""
import math,hashlib,json
from neural_fabric import Event
from tiered import prediction_event,fit,archived_days
from feedback import boundary
from native_handoff import research_replay
from mainline import check_manifest,ROOT

def compare(native, predictions):
    if native['decision_authority'] is not False or native['shadow_only'] is not True:raise ValueError('native authority')
    views={}; clocks=set(); horizons=set()
    for p in predictions:
        a=p.payload
        if p.source!='L1_proxy' or p.mode!='retrospective' or a['authenticated_labels'] is not False or a['decision_authority'] is not False or a['shadow_only'] is not True or a['task']!='direction':raise ValueError('invalid prediction scope')
        h=a['horizon']; clocks.add((p.occurred,p.received,a['prefix_sha256']))
        if h in horizons or h not in (5,15,30,60,120):raise ValueError('duplicate or invalid horizon')
        horizons.add(h); votes={}
        if set(a['probabilities'])!={'classical','fidelity'} or a['classes']!=['up','down','range']:raise ValueError('model contract')
        for name,probs in a['probabilities'].items():
            if len(probs)!=3 or not all(type(x) in (int,float) and math.isfinite(x) and 0<=x<=1 for x in probs) or abs(sum(probs)-1)>1e-9:raise ValueError('probability contract')
            votes[name]=None if a['abstentions'][name] or probs.count(max(probs))!=1 else a['classes'][probs.index(max(probs))]
        views[str(h)]={'votes':votes,'probabilities':a['probabilities'],'fit_sha256':a['fit_sha256']}
    if len(clocks)>1:raise ValueError('mixed decision context')
    votes=[v for h in views.values() for v in h['votes'].values()]
    consensus=votes[0] if horizons=={5,15,30,60,120} and votes and None not in votes and len(set(votes))==1 and native['context']['contiguous_61'] else None
    return {'views':views,'regimes':native['context']['routing']['regimes'],'research_consensus':consensus,'action':'WAIT','reason':'no_authenticated_option_evidence','decision_authority':False,'risk_approved':False,'execution_allowed':False,'fusion_calibrated':False}

def smoke():
    check_manifest(ROOT/'validation/070-integration-mainline/dependencies.json')
    days=archived_days(); models=[fit(days,h) for h in (5,15,30,60,120)]; day=models[0].evaluation_dates[0]; i=60; t=boundary(day,i)
    engine,j=research_replay(max_events=32)
    try:
        native=engine.retrospective('native-071',t,t)
        predictions=[prediction_event(m,day,i,{k:days[day][k] for k in range(i+1)},t,'proxy-071:'+str(m.horizon)) for m in models]
        for p in predictions:j.append(p)
        result=compare(native,predictions)
        raw=json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)
        p=predictions[0]; j.append(Event('decision-071','risk','research_decision_gate',p.occurred,p.received,hashlib.sha256(raw.encode()).hexdigest(),'retrospective',result))
        return result|{'journal_events':len(list(j.replay(p.received)))}
    finally:j.close()
