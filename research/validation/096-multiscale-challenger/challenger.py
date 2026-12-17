"""Fixed multiscale causal challenger. Development comparison only, never native replacement."""
import math,statistics as st,json,sqlite3,time,sys,hashlib
from pathlib import Path
from datetime import datetime
from train import sample,DB,I,H
from expanded import END,folds,KEYS
from tiered import digest
CL={'ML01':('down','range','up'),'ML02':('no','yes'),'ML03':(0,1),'ML04':(0,1)}
TEMPS=(.5,.75,1.,1.5,2.,3.)
# Fixed diagnostic threshold; native models and thresholds untouched.
THRESHOLD=.65

def vector(prices,i=I):
 if not all(k in prices for k in range(i-60,i+1)):raise ValueError('incomplete prefix')
 p=[prices[k] for k in range(i-60,i+1)]
 if any(not math.isfinite(x) or x<=0 for x in p):raise ValueError('invalid price')
 r=[math.log(b/a) for a,b in zip(p,p[1:])];x=[]
 for w in (5,15,30,60):
  a=r[-w:];v=st.pstdev(a);travel=sum(abs(z) for z in a);x.extend((sum(a),v,sum(a)/travel if travel else 0.,p[-1]/max(p[-w-1:])-1,p[-1]/min(p[-w-1:])-1))
 return x

def collect():
 out=[];skip=[]
 with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
  ds=[r[0] for r in c.execute("select session from coverage where series='nifty' and regular_count=375 and session<? order by session",(END,))]
  for d in ds:
   start=int(datetime.fromisoformat(d+'T09:15:00+05:30').timestamp());rows=c.execute("select end,c from index_bars where series='nifty' and session=? and window=1 and end<=? order by end",(d,start+(I+H+1)*60)).fetchall()
   if len(rows)!=I+H+1 or any(t!=start+(i+1)*60 or not math.isfinite(v) or v<=0 for i,(t,v) in enumerate(rows)):skip.append(d);continue
   prices={i:v for i,(_,v) in enumerate(rows)};s=sample(d,prices);s['x']=vector(prices);out.append(s)
 return out,skip

def softmax(z):
 m=max(z);a=[math.exp(v-m) for v in z];return [v/sum(a) for v in a]
def cross(p,y):return -math.log(max(1e-15,p[y]))
def fit(k,tr,ca):
 if not max(s['matured'] for s in tr)<min(s['t'] for s in ca):raise ValueError('overlapping labels')
 classes=CL[k];cols=list(zip(*(s['x'] for s in tr)));scale=[(st.mean(c),max(st.pstdev(c),1e-9)) for c in cols];w=[[0.]*(len(cols)+1) for _ in classes]
 def x(s):return [1.]+[max(-4.,min(4.,(v-m)/sd)) for v,(m,sd) in zip(s['x'],scale)]
 def logits(s):return [sum(a*b for a,b in zip(row,x(s))) for row in w]
 for _ in range(100):
  g=[[0.]*len(w[0]) for _ in classes]
  for s in tr:
   v=x(s);p=softmax(logits(s));y=classes.index(s['labels'][k])
   for j,row in enumerate(g):
    err=p[j]-(j==y)
    for q in range(len(v)):row[q]+=err*v[q]
  for j,row in enumerate(w):
   for q in range(len(row)):row[q]-=.15*(g[j][q]/len(tr)+(.1*row[q] if q else 0))
 def predict(s,temp):return softmax([z/temp for z in logits(s)])
 temp=min(TEMPS,key=lambda t:sum(cross(predict(s,t),classes.index(s['labels'][k])) for s in ca));prior=[(1+sum(s['labels'][k]==y for s in tr))/(len(tr)+len(classes)) for y in classes]
 return lambda s:predict(s,temp),prior,digest({'scale':scale,'weights':w,'temperature':temp,'classes':classes})
def run(rows):
 out={k:[] for k in KEYS};hashes=[]
 for tr,ca,ev in folds(rows):
  assert max(s['matured'] for s in ca)<min(s['t'] for s in ev)
  for k in KEYS:
   pred,prior,h=fit(k,tr,ca);again,_,h2=fit(k,tr,ca);assert h==h2;hashes.append([k,ev[0]['day'],h]);classes=CL[k];maj=max(range(len(prior)),key=prior.__getitem__)
   for s in ev:
    p=pred(s);assert p==again(s);y=classes.index(s['labels'][k]);a=max(range(len(p)),key=p.__getitem__);eligible=max(p)>=THRESHOLD and (k not in ('ML03','ML04') or a==1)
    out[k].append({'day':s['day'],'y':y,'pred':a,'accepted':eligible,'majority':maj,'p':p,'prior':prior,'loss':cross(p,y),'prior_loss':cross(prior,y),'brier':sum((v-(j==y))**2 for j,v in enumerate(p)),'prior_brier':sum((v-(j==y))**2 for j,v in enumerate(prior))})
 return out,hashes
def summary(a):
 n=len(a);b=[x for x in a if x['accepted']];m=len(b)
 return {'n':n,'accepted':m,'accepted_correct':sum(x['pred']==x['y'] for x in b),'accepted_accuracy':sum(x['pred']==x['y'] for x in b)/m if m else None,'majority_same_rows':sum(x['majority']==x['y'] for x in b)/m if m else None,'raw_accuracy':sum(x['pred']==x['y'] for x in a)/n,'majority_accuracy':sum(x['majority']==x['y'] for x in a)/n,'logloss':sum(x['loss'] for x in a)/n,'prior_logloss':sum(x['prior_loss'] for x in a)/n,'brier':sum(x['brier'] for x in a)/n,'prior_brier':sum(x['prior_brier'] for x in a)/n,'release':'BLOCKED'}
if __name__=='__main__':
 t=time.monotonic();rows,skips=collect();out,hashes=run(rows);print(json.dumps({'scope':'development_challenger_reuses_previously_evaluated_folds','features':'completed 5/15/30/60-minute close-derived return, volatility, efficiency, distance to extremes','threshold':THRESHOLD,'native_thresholds_changed':False,'sessions':len(rows),'skipped':skips,'data_sha256':digest(rows),'model_hashes':hashes,'summary':{k:summary(a) for k,a in out.items()},'predictions':out,'seconds':time.monotonic()-t,'independent_holdout':False,'execution_authority':False,'promotion':False},sort_keys=True,allow_nan=False))
