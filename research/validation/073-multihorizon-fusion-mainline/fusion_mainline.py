"""Development-only fusion across distinct horizons; never fabricates option evidence."""
import hashlib,json
from tiered import archived_days,feature,prediction_event
from fusion import fit_fusion,evaluate
from feedback import boundary
from direction_gate import compare
from native_handoff import research_replay
from neural_fabric import Event
from mainline import ROOT,check_manifest
H=(5,15,30,60,120)
def run():
    check_manifest(ROOT/'validation/070-integration-mainline/dependencies.json')
    days=archived_days(); models={}; reports={}; blocked={}
    for h in H:
        try:models[h]=fit_fusion(days,h)
        except ValueError as e:blocked[str(h)]=str(e);continue
        reports[str(h)]=evaluate(models[h],days)
    if not models:raise ValueError('no eligible development models')
    dates=set.intersection(*(set(f.model.evaluation_dates) for f in models.values())); day=min(dates);i=60;t=boundary(day,i)
    prefix={k:days[day][k] for k in range(i+1)}
    engine,j=research_replay(max_events=32)
    try:
        native=engine.retrospective('native-073',t,t)
        ps=[prediction_event(f.model,day,i,prefix,t,'proxy-073:'+str(h)) for h,f in models.items()]
        for p in ps:j.append(p)
        decision=compare(native,ps)
        views={str(h):{'probabilities':f.predict(day,feature(prefix,i)), 'fit_sha256':f.fusion_sha256,'horizon_minutes':h} for h,f in models.items()}
        decision.update(fused_views=views,fusion_calibrated=True,all_horizons_available=set(models)==set(H),fusion_scope='same-horizon development calibration; no averaging across horizons',independent_holdout=False)
        raw=json.dumps(decision,sort_keys=True,separators=(',',':'),allow_nan=False);p=ps[0]
        j.append(Event('decision-073','risk','research_fusion_gate',p.occurred,p.received,hashlib.sha256(raw.encode()).hexdigest(),'retrospective',decision))
        return {'development_sessions':len(days),'reports':reports,'blocked':blocked,'decision':decision,'journal_events':len(list(j.replay(p.received))),'production_certified':False}
    finally:j.close()
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
