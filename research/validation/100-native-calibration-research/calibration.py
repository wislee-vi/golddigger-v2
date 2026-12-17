"""Offline probability calibration study of original native model scores; no execution authority."""
import math,statistics as st,json,time
from collections import Counter
from train import fit,typed,model_digest
from expanded import collect,folds,KEYS
from challenger import CL,softmax,cross
from ml_shadow import REGISTRY
from tiered import digest

def raw(k,m,s):
 x,_=typed(k,s);api=REGISTRY[k].api
 if not m.scale:return None
 if k in ('ML01','ML02'):
  z=api._map(x,m.scale);sim=[api.fidelity(z,u) for u in m.xs]
  if k=='ML01':return tuple(sum(v for v,y in zip(sim,m.ys) if y==j)/m.ys.count(j) for j in range(3))
  beta,bias=m.params;return (0.,api._dot(beta,sim)+bias)
 v=m._vector(x);return (0.,m._score(v))

def fit_calibrator(xs,ys,n):
 if len(xs)!=len(ys) or not xs or len(set(ys))!=n:raise ValueError('insufficient calibration classes')
 if any(len(x)!=n or any(not math.isfinite(v) for v in x) for x in xs):raise ValueError('invalid score')
 # Logit contrasts retain class ordering; use natural-prevalence intercepts and a shared nonnegative slope.
 z=[tuple(v-st.mean(x) for v in x) for x in xs];sd=max(1e-8,st.pstdev([v for x in z for v in x]));prior=[(ys.count(j)+1)/(len(ys)+n) for j in range(n)];b=[math.log(p) for p in prior];a=0.
 for _ in range(160):
  ga=0.;gb=[0.]*n
  for x,y in zip(z,ys):
   q=softmax([a*v/sd+b[j] for j,v in enumerate(x)])
   for j,v in enumerate(x):
    e=q[j]-(j==y);ga+=e*v/sd;gb[j]+=e
  a=max(0.,min(4.,a-.03*(ga/len(xs)+.1*a)))
  b=[v-.03*g/len(xs) for v,g in zip(b,gb)]
 return (a,tuple(b),sd)

def predict(x,params):
 a,b,sd=params;m=st.mean(x);return softmax([a*(v-m)/sd+c for v,c in zip(x,b)])

def experiment():
 t=time.monotonic();rows,skip=collect();out={k:[] for k in KEYS};hashes=[]
 for tr,ca,ev in folds(rows):
  assert max(s['matured'] for s in ca)<min(s['t'] for s in ev)
  for k in KEYS:
   m=fit(k,tr,ca,ev[0]['t'])[0];classes=CL[k];prior=[(sum(s['labels'][k]==y for s in tr)+1)/(len(tr)+len(classes)) for y in classes];c=[(raw(k,m,s),classes.index(s['labels'][k])) for s in ca];params=None
   if all(x is not None for x,y in c) and len({y for x,y in c})==len(classes):
    params=fit_calibrator([x for x,y in c],[y for x,y in c],len(classes));assert params==fit_calibrator([x for x,y in c],[y for x,y in c],len(classes))
   hashes.append({'model':k,'first_evaluation':ev[0]['day'],'native_sha256':model_digest(m),'calibration_sha256':digest(params)})
   for s in ev:
    x=raw(k,m,s);q=predict(x,params) if x is not None and params is not None else None;y=classes.index(s['labels'][k]);out[k].append({'day':s['day'],'y':y,'probability':q,'prior':prior,'loss':cross(q,y) if q is not None else None,'prior_loss':cross(prior,y)})
 return {'scope':'native score probability calibration research only; reused retrospective development folds','sessions':len(rows),'skipped':skip,'models':out,'hashes':hashes,'seconds':time.monotonic()-t,'native_source_modified':False,'independent_holdout':False,'production_certified':False}

def summarize(rows):
 a=[r for r in rows if r['probability'] is not None];n=len(a)
 return {'observations':len(rows),'calibrated':n,'logloss':sum(r['loss'] for r in a)/n if n else None,'prior_logloss':sum(r['prior_loss'] for r in a)/n if n else None,'brier':sum(sum((p-(j==r['y']))**2 for j,p in enumerate(r['probability'])) for r in a)/n if n else None,'prior_brier':sum(sum((p-(j==r['y']))**2 for j,p in enumerate(r['prior'])) for r in a)/n if n else None}
if __name__=='__main__':
 x=experiment();x['summary']={k:summarize(v) for k,v in x['models'].items()};print(json.dumps(x,sort_keys=True,allow_nan=False))
