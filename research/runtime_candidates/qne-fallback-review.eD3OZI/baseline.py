"""Predeclared index-only probability fallback. Not native, not an action."""
from collections import Counter
import hashlib,json,math,sys
from pathlib import Path
from adapter import REF, H, I, ROOT, digest, source, typed_inputs, hashbytes
from train import archived_days,sample
K=('up','down','range')
PIN='6cbbf1cacbf89bd6172122d1afebfb0e5cc724c8a2b4f42cd9e4445137bfcbb1'
SHRINK=8
def priors(group):
 c=Counter(x['labels']['ML01'] for x in group)
 return {k:(c[k]+1)/(len(group)+len(K)) for k in K}
def negative(x):
 return x[-1]<x[0]
def predict(rows,prices):
 side=negative(prices); g=[r for r in rows if negative(r['prices'])==side]
 c=Counter(x['labels']['ML01'] for x in g);prior=priors(rows)
 p={k:(c[k]+SHRINK*prior[k])/(len(g)+SHRINK) for k in K}
 return p,side,len(g)
def labels(p,negative_prefix):
 return {
  'ML01':{'classes':p,'target':'20-minute NIFTY direction'},
  'ML02':{'probability':p['up'],'target':'20-minute upside above the pre-decision band'},
  'ML03':{'probability':p['down'],'target':'20-minute downside below the pre-decision band'},
  'ML04':{'probability':p['up'] if negative_prefix else 0.0,'target':'negative five-minute prefix followed by 20-minute upside above the band','eligible_setup':negative_prefix},
 }
def trained():
 raw=REF.read_bytes()
 if hashbytes(raw)!=PIN:raise ValueError('frozen research labels changed')
 ref=json.loads(raw); days=archived_days(); records={k:sample(k,v) for k,v in sorted(days.items())}
 if digest(list(records.values()))!=ref['data_sha256']:
  # GD093 uses its insertion-ordered digest, not the adapter’s canonical hash.
  from train import digest as native_digest
  if native_digest(list(records.values()))!=ref['data_sha256']:raise ValueError('label lineage mismatch')
 tr=[records[d] for name in ('train','calibration') for d in ref['splits'][name]]
 ev=[records[d] for d in ref['splits']['development_evaluation']]
 assert tr[-1]['matured']<ev[0]['t']
 prior=priors(tr);loss0=loss=b0=b=0.0
 for x in ev:
  p,_,n=predict(tr,x['prices']);y=x['labels']['ML01']
  loss-=math.log(p[y]);loss0-=math.log(prior[y])
  b+=sum((p[k]-(k==y))**2 for k in K)
  b0+=sum((prior[k]-(k==y))**2 for k in K)
 return tr,{'scope':'previously_explored_development_not_acceptance','sessions':len(ev),'base_rate_log_loss':loss0/len(ev),'fallback_log_loss':loss/len(ev),'base_rate_brier':b0/len(ev),'fallback_brier':b/len(ev)}
def run(day):
 tr,report=trained();prefix,sha=source(day);asof,_=typed_inputs(day,prefix)
 if tr[-1]['matured']>=asof:raise ValueError('in-sample fallback')
 _,neg,n=predict(tr,[r[-1] for r in prefix[-6:]])
 p=priors(tr)
 return {'session':day,'scope':'retrospective_index_probability_baseline','execution_authority':False,'production_certified':False,
         'source_sha256':sha,'prefix_sha256':digest(prefix),'fit_sha256':digest({'method':'smoothed_base_rate_v1','alpha':1,'cuts':[r['day'] for r in tr],'source':PIN}),
         'as_of_epoch':asof*60,'outcome_due_epoch':(asof+H)*60,'training_sessions':len(tr),'matching_prefix_sessions':n,
         'method':'smoothed historical base rate; sign-conditioned challenger was not promoted','development_check':report,'models':labels(p,neg)}
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True,allow_nan=False))
