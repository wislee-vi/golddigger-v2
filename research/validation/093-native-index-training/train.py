"""Native ML01–04 retrospective underlying-only research. No execution authority."""
import json,hashlib,statistics,math,sys,sqlite3
from pathlib import Path
from datetime import datetime,timezone
from dataclasses import asdict
from ml_shadow import REGISTRY
from tiered import archived_days,CUTOFF,digest
DB=Path('/var/lib/gdv2-test/083-canonical/history.sqlite3')
H=20; I=60
# Freeze one observation per session; same approved pre-Nov25 archive and 34/8/12 split.
# Use fixed pre-decision volatility band, not outcome-optimized thresholds.
def sample(day,prices,i=I):
 if not all(k in prices for k in range(i-5,i+H+1)):raise ValueError('gap')
 p=[prices[k] for k in range(i-5,i+1)];r=[b/a-1 for a,b in zip(p,p[1:])];past=p[-1]/p[0]-1;future=prices[i+H]/p[-1]-1;band=statistics.pstdev(r)*math.sqrt(H)
 label='up' if future>band else 'down' if future<-band else 'range';t=int(datetime.fromisoformat(day+'T09:15:00+05:30').timestamp())//60+i+1
 return {'day':day,'t':t,'prices':p,'returns':r,'matured':t+H,'labels':{'ML01':label,'ML02':'yes' if label=='up' else 'no','ML03':int(label=='down'),'ML04':int(past<0 and label=='up')}}
def typed(k,s):
 m=REGISTRY[k].api;t=s['t']
 if k in ('ML01','ML02'):return m.Snapshot(t//1440,t,tuple((t-5+j,v) for j,v in enumerate(s['prices']))),m.Outcome(t,s['matured'],s['labels'][k])
 return m.Window(t,tuple((t-4+j,v) for j,v in enumerate(s['returns']))),m.Label(t,s['matured'],s['labels'][k])
def model_digest(m):
 # Infinite threshold is an explicit abstention state, not JSON NaN.
 def clean(v):
  if isinstance(v,float) and not math.isfinite(v):return 'infinity' if v>0 else '-infinity'
  if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
  if isinstance(v,(list,tuple)):return [clean(x) for x in v]
  return v
 return digest(clean(asdict(m)))
def fit(k,train,cal,cut):
 if not max(s['matured'] for s in train)<min(s['t'] for s in cal) or not max(s['matured'] for s in cal)<cut:raise ValueError('split overlap')
 m=REGISTRY[k].api;rows,labels=zip(*(typed(k,s) for s in train+cal));boundary=cal[0]['t']//1440*1440;test=cut//1440*1440
 if k in ('ML01','ML02'):return m.fit_pair(k,rows,labels,calibration=boundary,test=test,as_of=test,embargo=30)[:2]
 return m.fit_pair(k,rows,labels,calibration_start=boundary,test_start=test)
def evaluate(k,model,rows):
 accepted=correct=0;prob=[];out=[]
 for s in rows:
  x,y=typed(k,s);p=model.predict(x);label=s['labels'][k]
  if k in ('ML01','ML02'):decision=None if p=='unknown' else p;pr=None
  else:decision=1 if p.confirmed else None;pr=p.probability
  if decision is not None:accepted+=1;correct+=int(decision==label)
  if pr is not None:prob.append((pr,label))
  out.append({'day':s['day'],'prediction':decision,'probability':pr,'label':label})
 return {'n':len(rows),'accepted':accepted,'correct_accepted':correct,'coverage':accepted/len(rows),'brier':sum((p-y)**2 for p,y in prob)/len(prob) if prob else None,'predictions':out}
def main():
 days=archived_days();dates=sorted(days);assert len(dates)==56 and max(dates)<CUTOFF
 # Check canonical price lineage for every full selected prefix and outcome, not just a sample.
 with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
  for d in dates:
   start=int(datetime.fromisoformat(d+'T09:15:00+05:30').timestamp());rows=c.execute("select end,c from index_bars where series='nifty' and session=? and window=1 and end<=? order by end",(d,start+(I+H+1)*60)).fetchall();assert rows==[(start+(i+1)*60,days[d][i]) for i in range(I+H+1)],d
 samples=[sample(d,days[d]) for d in dates];tr=samples[:34];ca=samples[35:43];ev=samples[44:];cut=ev[0]['t'];models={}
 for k in ('ML01','ML02','ML03','ML04'):
  a=fit(k,tr,ca,cut);b=fit(k,tr,ca,cut);assert [model_digest(x) for x in a]==[model_digest(x) for x in b]
  models[k]={'source_sha256':REGISTRY[k].sha256,'fit_sha256':[model_digest(x) for x in a],'class_counts':{part:{str(y):sum(s['labels'][k]==y for s in rows) for y in set(s['labels'][k] for s in rows)} for part,rows in [('train',tr),('calibration',ca),('evaluation',ev)]},'challenger':evaluate(k,a[0],ev),'baseline':evaluate(k,a[1],ev),'deterministic':True}
 return {'scope':'retrospective_underlying_only','label_definition':'20-minute future return versus pre-decision five-return population volatility times sqrt(20); reversal = negative five-minute prefix and positive outcome above band','decision_minute':I,'horizon':H,'data_sha256':digest(samples),'splits':{'train':[s['day'] for s in tr],'calibration':[s['day'] for s in ca],'development_evaluation':[s['day'] for s in ev]},'models':models,'blocked':{k:'requires model-specific authenticated option or lifecycle evidence' if int(k[2:])<=10 else 'requires separate validated prediction outcome adapter' for k in REGISTRY if k not in models},'independent_holdout':False,'execution_authority':False,'promotion':False}
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,allow_nan=False))
