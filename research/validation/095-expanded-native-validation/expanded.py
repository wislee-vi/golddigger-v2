"""Predeclared historical rolling folds; no sealed holdout or promotion."""
import json,sqlite3,sys,hashlib,time,math
from datetime import datetime
from pathlib import Path
from train import sample,fit,evaluate,model_digest,DB,I,H
from acceptance import audit
from ml_shadow import REGISTRY
from tiered import digest
KEYS=('ML01','ML02','ML03','ML04')
# End before the earlier development archive. Fixed 80/40/20 sessions, two one-session embargoes.
# No class-based sampling, no threshold changes, no optimization using evaluation labels.
END='2026-09-01'; TRAIN=80; CAL=40; EVAL=20; SPAN=142

def collect(db=DB):
 with sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True) as c:
  dates=[r[0] for r in c.execute("select session from coverage where series='nifty' and regular_count=375 and session<? order by session",(END,))];out=[];skipped=[]
  for d in dates:
   start=int(datetime.fromisoformat(d+'T09:15:00+05:30').timestamp());rows=c.execute("select end,c from index_bars where series='nifty' and session=? and window=1 and end<=? order by end",(d,start+(I+H+1)*60)).fetchall()
   if len(rows)!=I+H+1 or any(t!=start+(i+1)*60 or not math.isfinite(v) or v<=0 for i,(t,v) in enumerate(rows)):
    skipped.append(d);continue
   out.append(sample(d,{i:v for i,(_,v) in enumerate(rows)}))
 return out,skipped

def folds(rows):
 for i in range(0,len(rows)-SPAN+1,SPAN):
  x=rows[i:i+SPAN];yield x[:TRAIN],x[TRAIN+1:TRAIN+1+CAL],x[TRAIN+CAL+2:]

def run(rows):
 results=[]
 for tr,ca,ev in folds(rows):
  cut=ev[0]['t'];m={};dates=[s['day'] for s in ev]
  for k in KEYS:
   a=fit(k,tr,ca,cut);b=fit(k,tr,ca,cut);assert [model_digest(x) for x in a]==[model_digest(x) for x in b]
   r={'fit_sha256':[model_digest(x) for x in a],'source_sha256':REGISTRY[k].sha256,'class_counts':{part:{str(y):sum(s['labels'][k]==y for s in z) for y in set(s['labels'][k] for s in z)} for part,z in [('train',tr),('calibration',ca),('evaluation',ev)]},'challenger':evaluate(k,a[0],ev),'baseline':evaluate(k,a[1],ev)};m[k]={'evaluation':r,'audit':audit(k,r,dates)}
  results.append({'train':[s['day'] for s in tr],'calibration':[s['day'] for s in ca],'evaluation':dates,'models':m})
 return results

def aggregate(fs):
 out={}
 for k in KEYS:
  a=[f['models'][k]['evaluation']['challenger'] for f in fs];b=[f['models'][k]['evaluation']['baseline'] for f in fs];n=sum(x['n'] for x in a);accepted=sum(x['accepted'] for x in a);correct=sum(x['correct_accepted'] for x in a);maj=sum(sum(p['prediction'] is not None and p['label']==f['models'][k]['audit']['training_majority'] for p in f['models'][k]['evaluation']['challenger']['predictions']) for f in fs)
  out[k]={'n':n,'accepted':accepted,'correct':correct,'coverage':accepted/n,'accepted_accuracy':correct/accepted if accepted else None,'majority_same_rows':maj/accepted if accepted else None,'classical_accepted':sum(x['accepted'] for x in b),'classical_correct':sum(x['correct_accepted'] for x in b),'folds_with_calibration_missing_classes':sum('calibration_missing_classes' in f['models'][k]['audit']['blockers'] for f in fs),'folds_with_no_predictions':sum(not x['accepted'] for x in a),'production_acceptance':'BLOCKED','reason':'retrospective development only; independent forward evidence and reviewer absent'}
 return out
if __name__=='__main__':
 t=time.monotonic();rows,skipped=collect();fs=run(rows);assert fs
 print(json.dumps({'scope':'expanded_retrospective_development','selection':{'end_exclusive':END,'train':TRAIN,'calibration':CAL,'evaluation':EVAL,'embargo_sessions':1,'stride':SPAN,'thresholds_unchanged':True},'available_sessions':len(rows),'skipped':skipped,'data_sha256':digest(rows),'folds':fs,'aggregate':aggregate(fs),'seconds':time.monotonic()-t,'independent_holdout':False,'production_certified':False,'promotion':False},sort_keys=True,allow_nan=False))
