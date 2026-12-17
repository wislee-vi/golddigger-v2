"""Research-only threshold adjustment, with disjoint calibration/selection/evaluation."""
import json,time,math,numpy as np
from models import Model,CL,THRESHOLDS,cusum,extract
from replay import row,stats
from expanded import collect,folds
from tiered import digest
GRID=(.50,.55,.60,.65,.70,.75,.80,.85,.90,.95)
MIN_ACCEPTED=4 # diagnostic minimum in a 15-session threshold-selection split; not release criterion

def decisions(k,p,g,threshold):
 p=np.asarray(p);g=np.asarray(g);a=np.argmax(p,axis=1);ok=np.isfinite(p).all(axis=1)&(p.max(axis=1)>=threshold)
 if k in ('ML03','ML04'):ok&=a==1
 if k=='ML04':ok&=g>=.5
 return np.where(ok,a,-1)

def choose(k,p,g,y,majority):
 # Select only using separate historical threshold-selection data. A majority-only
 # classifier cannot qualify for a directional threshold recommendation.
 candidates=[]
 for t in GRID:
  pred=decisions(k,p,g,t);a=pred!=-1;n=int(a.sum());correct=int((pred[a]==y[a]).sum());base=int((y[a]==majority).sum())
  directional=bool(np.any(pred==0) and np.any(pred==2)) if k=='ML01' else bool(np.any(pred==1))
  if n>=MIN_ACCEPTED and correct>base and directional:candidates.append((correct/n,n,t))
 return max(candidates)[2] if candidates else None

def observations(m,k,ss):
 rr=[row(k,s) for s in ss];_,p=m.predict(rr);g=cusum(m.scale(extract([r.prices for r in rr],k))) if k=='ML04' and m.ready else np.zeros(len(rr));y=np.array([CL[k].index(r.label) for r in rr]);return rr,p,g,y

def records(rr,p,g,y,m,pred):
 return [{'day':r.day,'y':int(v),'pred':int(a),'p':q.tolist() if np.isfinite(q).all() else None,'prior':m.prior.tolist(),'majority':m.majority,'cusum':float(c)} for r,v,a,q,c in zip(rr,y,pred,p,g)]
def run():
 t=time.monotonic();rows,skips=collect();res={k:{'fixed':[],'selected':[],**{str(v):[] for v in GRID}} for k in CL};selections=[]
 for tr,ca,ev in folds(rows):
  # 24 probability-calibration sessions, 1 embargo session, 15 threshold-selection sessions.
  c1,sel=ca[:24],ca[25:];assert max(s['matured'] for s in c1)+30<sel[0]['t'] and max(s['matured'] for s in sel)+30<ev[0]['t']
  for k in CL:
   m=Model(k,True).fit([row(k,s) for s in tr],[row(k,s) for s in c1],sel[0]['t']);sr,sp,sg,sy=observations(m,k,sel);threshold=choose(k,sp,sg,sy,m.majority);rr,p,g,y=observations(m,k,ev);selections.append({'model':k,'eval_first':ev[0]['day'],'threshold':threshold,'ready':m.ready,'selection_sessions':len(sel)})
   for name,v in [('fixed',THRESHOLDS[k]),('selected',threshold)]+[(str(x),x) for x in GRID]:
    pred=decisions(k,p,g,v) if v is not None else np.full(len(rr),-1,dtype=int);res[k][name].extend(records(rr,p,g,y,m,pred))
 return {'scope':'retrospective threshold development; same historical dates previously evaluated; no independent holdout','grid':GRID,'min_selection_accepted':MIN_ACCEPTED,'split':'80 training / 24 calibration / 15 threshold selection / 20 evaluation; separate embargo sessions','selection_rule':'maximum selection accuracy above training majority with directional calls and minimum accepted count; otherwise abstain','data_sha256':digest(rows),'sessions':len(rows),'skipped':skips,'summary':{k:{n:stats(k,a) for n,a in v.items()} for k,v in res.items()},'selections':selections,'seconds':time.monotonic()-t,'production_certified':False,'promotion':False,'execution_authority':False,'independent_holdout':False}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,allow_nan=False))
