"""Native model time-of-day specialists, historical development only."""
import sqlite3,json,math,time,sys,hashlib
from collections import Counter
from pathlib import Path
from train import sample,fit,evaluate,model_digest,DB,H
from expanded import folds,KEYS,END
from intraday import read
from ml_shadow import REGISTRY
from challenger import CL
from tiered import digest
CLOCKS=(60,180,300)
def collect():
 groups={i:[] for i in CLOCKS};skips=[]
 with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
  c.execute('begin');dates=[x[0] for x in c.execute("select session from coverage where series='nifty' and regular_count=375 and session<? order by session",(END,))]
  for d in dates:
   a=read(c,d,'nifty')
   if a is None:skips.append(d);continue
   p={i:r[4] for i,r in enumerate(a)}
   for i in CLOCKS:groups[i].append(sample(d,p,i))
 return groups,skips

def metrics(k,rows):
 n=len(rows);a=[p for p in rows if p['prediction'] is not None];classes=CL[k];detail={}
 for y in classes:
  actual=sum(p['label']==y for p in rows);calls=sum(p['prediction']==y for p in a);tp=sum(p['prediction']==p['label']==y for p in a);detail[str(y)]={'actual':actual,'calls':calls,'true_positive':tp,'precision':tp/calls if calls else None,'recall':tp/actual if actual else None}
 return {'samples':n,'accepted':len(a),'correct':sum(p['prediction']==p['label'] for p in a),'accuracy':sum(p['prediction']==p['label'] for p in a)/len(a) if a else None,'coverage':len(a)/n,'majority_accuracy_same_accepted':sum(p['majority']==p['label'] for p in a)/len(a) if a else None,'per_class':detail,'production_acceptance':'BLOCKED'}
def run(rows):
 out={k:{'native':[],'classical':[]} for k in KEYS};hashes=[];fold_count=0
 for tr,ca,ev in folds(rows):
  fold_count+=1;cut=ev[0]['t']
  for k in KEYS:
   a=fit(k,tr,ca,cut);b=fit(k,tr,ca,cut);hs=[model_digest(x) for x in a];assert hs==[model_digest(x) for x in b];maj=max(CL[k],key=lambda y:sum(s['labels'][k]==y for s in tr));hashes.append({'key':k,'source_sha256':REGISTRY[k].sha256,'fit_sha256':hs,'train_first':tr[0]['day'],'train_last':tr[-1]['day'],'calibration_first':ca[0]['day'],'calibration_last':ca[-1]['day'],'evaluation_first':ev[0]['day'],'evaluation_last':ev[-1]['day']})
   for name,m in zip(('native','classical'),a):
    p=evaluate(k,m,ev)['predictions'];out[k][name].extend(dict(x,majority=maj) for x in p)
 return {'folds':fold_count,'samples_sha256':digest(rows),'models':{k:{name:metrics(k,p) for name,p in a.items()} for k,a in out.items()},'predictions':out,'fit_hashes':hashes}
if __name__=='__main__':
 t=time.monotonic();g,skip=collect();out={str(i):run(g[i]) for i in CLOCKS};aggregate={k:{n:metrics(k,[p for c in out.values() for p in c['predictions'][k][n]]) for n in ('native','classical')} for k in KEYS};print(json.dumps({'scope':'native retrospective time-of-day specialists; historical sessions previously used for development','clocks':CLOCKS,'horizon':H,'sessions':len(g[CLOCKS[0]]),'skipped':skip,'native_source_and_thresholds_unchanged':True,'deterministic_fits':True,'clock_results':out,'aggregate':aggregate,'seconds':time.monotonic()-t,'independent_holdout':False,'execution_authority':False,'promotion':False,'production_certified':False},sort_keys=True,allow_nan=False))
