"""Descriptive actual-data alternatives for ML09–12; no model fitting."""
from collections import Counter
from datetime import timezone,timedelta
from hashlib import sha256
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
from math import isfinite
import json,re,sqlite3,sys

MATCH=Path('/srv/gdv2-research/my-patterns.1ObppZ/matching.py')
ARCH=Path('/run/gdv2-patterns-input')
STATE=Path('/var/lib/gdv2-desk-forecast')
IST=timezone(timedelta(hours=5,minutes=30))
HORIZON=15
CLASSES=('up','down','range')

def filehash(p):
 with p.open('rb') as f:
  h=sha256()
  for c in iter(lambda:f.read(131072),b''):h.update(c)
  return h.hexdigest()

def duration(ep,excluded,days,n,source_pin):
 bounded=0;night=0;distinct=set()
 for a,b,_,_ in ep:
  if a.tzinfo is not None or b.tzinfo is not None or b<a:raise ValueError('exchange-local timestamp')
  night+=a.date()!=b.date()
  if 60<=(b-a).total_seconds()<=7200:
   bounded+=1;distinct.add(a.replace(tzinfo=IST).astimezone(timezone.utc).date())
 return {'matching_sha256':source_pin,'archive_sessions':len(days),'unique_fill_records':n,'closed_observed_episodes':len(ep),
  'overnight_observed_episodes':night,'supported_duration_range_episodes':bounded,'distinct_utc_entry_days_with_bounded_duration':len(distinct),
  'excluded_matching_cases':dict(excluded),'min_native_training_days':4,'verified_opening_inventory':False,
  'frozen_entry_features_available':False,'independent_adjudicated_outcomes':0,'eligible_training_rows':0,
  'outcome_scope':'descriptive_observed_holding_time_only'}

def check_arch():
 pin=Path(__file__).with_name('matching.pin').read_text().strip()
 if filehash(MATCH)!=pin:raise ValueError('approved matching pin failed')
 spec=spec_from_file_location('gdv2_pinned_match',MATCH);m=module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
 f,d=m.load(ARCH);e,x=m.episodes(f,d)
 return duration(e,x,d,len(f),pin)

def fingerprint(p):
 r=p.stat(); wal=p.with_name(p.name+'-wal')
 if p.is_symlink() or not p.is_file() or r.st_size>100000000 or wal.exists() and wal.stat().st_size:raise ValueError('unverified snapshot')
 return r.st_ino,r.st_mtime_ns,r.st_size

def read_db(path,sql):
 before=fingerprint(path);root=filehash(path)
 with sqlite3.connect(path.as_uri()+'?immutable=1&mode=ro',uri=True) as db:
  db.execute('PRAGMA query_only=ON');raw=db.execute(sql,(HORIZON,)).fetchmany(20001)
 if len(raw)>20000 or fingerprint(path)!=before:raise ValueError('snapshot changed or exceeds cap')
 return raw,root

def indexed(rows):
 out={}
 for k,d,h,i,j,issued,p,b,v,at,actual,correct in rows:
  if any(type(t) is not int for t in (d,h,i,j,issued)) or h!=HORIZON or not 0<=i<j<375 or j-i!=h:raise ValueError('forecast identity')
  pre=f'{d}:{i}:{h}:'
  if not isinstance(k,str) or not k.startswith(pre) or not re.fullmatch('[a-f0-9]{64}',k[len(pre):]):raise ValueError('model pin')
  if not d+(i+1)*60+5<=issued<d+(j+1)*60:raise ValueError('forecast availability')
  if type(p) not in (int,float) or not isfinite(p) or p<=0 or type(b) not in (int,float) or not isfinite(b) or b<0:raise ValueError('market evidence scale')
  probs=json.loads(v)
  if type(probs) is not dict or set(probs)!=set(CLASSES) or any(type(q) not in (int,float) or not isfinite(q) or not 0<=q<=1 for q in probs.values()) or abs(sum(probs.values())-1)>1e-9:raise ValueError('probability schema')
  if at is not None:
   if type(at) is not int or at<d+(j+1)*60+5 or actual not in CLASSES or type(correct) is not int or correct!=int(max(CLASSES,key=probs.__getitem__)==actual):raise ValueError('outcome provenance')
  elif actual is not None or correct is not None:raise ValueError('orphan label')
  key=(d,i,j,h)
  if key in out:raise ValueError('duplicate stable clock key')
  out[key]=(issued,p,b,probs,at,actual,correct)
 return out

def calculate(pa,ob):
 left,right=map(indexed,(pa,ob));common=sorted(set(left)&set(right));n=0;quarantine=0;first={}
 for key in common:
  a,b=left[key],right[key]
  if a[1:4]!=b[1:4]:raise ValueError('matched anchor or prior conflicts')
  if a[0]!=b[0]:quarantine+=1;continue
  curr=(a[0],key,a,b); day=key[0]
  if day not in first or curr[:2]<first[day][:2]:first[day]=curr
  if a[4] is None or b[4] is None:continue
  if a[5:]!=b[5:]:raise ValueError('matched outcome conflicts')
  n+=1
 # Select before label or maturity, so an unresolved first issue is not replaced.
 samples=[a[-1] for _,_,a,b in first.values() if a[4] is not None and b[4] is not None]
 return {'horizon_minutes':HORIZON,'primary_rows':len(left),'secondary_rows':len(right),'clock_keys_joined':len(common),
  'exact_issue_matches':len(common)-quarantine,'quarantined_issue_clock_mismatch':quarantine,
  'both_outcomes_matured':n,'primary_only_clock_keys':len(left)-len(common),'secondary_only_clock_keys':len(right)-len(common),
  'selected_one_per_session':len(first),'behaviour_rows_after_dedup':len(samples),
  'behaviour_binary_counts':dict(Counter('correct' if s else 'incorrect' for s in samples)),
  'accepted_prospective_fold':False,'immutable_five_features_at_issue_missing':True,'eligible_training_rows':0,
  'minimum_distinct_days_per_train_and_calibration':20,'minimum_examples_per_class_in_each_fold':5}

def check_conf():
 s1='select p.id,p.day,p.horizon,p.origin,p.target,p.issued,p.price,p.band,p.probs,o.scored,o.actual,o.model_correct from predictions p left join outcomes o using(id) where p.horizon=?'
 s2='select p.id,p.day,p.horizon,p.origin,p.target,p.issued,p.price,p.band,p.classical,o.at,o.actual,o.class_ok from paired p left join judged o using(id) where p.horizon=?'
 a,h1=read_db(STATE/'forward.sqlite3',s1);b,h2=read_db(STATE/'paired.sqlite3',s2)
 return dict(calculate(a,b),source_database_sha256={'forward':h1,'paired':h2})

def report():
 e={}
 for k,q in (('closed_episodes',check_arch),('paired_confidence',check_conf)):
  try:e[k]={'status':'checked_descriptive',**q()}
  except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError,ArithmeticError) as exc:e[k]={'status':'source_unavailable_or_unverified','check_failure_class':type(exc).__name__}
 reasons={'ML09':'insufficient_causally_typed_reconciled_duration_episodes','ML10':'no_independent_trade_mistake_adjudication',
  'ML11':'insufficient_independent_daily_support_and_missing_issuance_features','ML12':'no_frozen_eligible_calibration_and_adaptation_cohorts'}
 m={k:dict(reason=r,eligible_training_rows=0,abstained=True,shadow_only=True,decision_authority=False,execution_authority=False) for k,r in reasons.items()}
 return {'evidence':e,'models':m,'training_or_policy_applied':False,'execution_authority':False,'production_certified':False}
if __name__=='__main__':print(json.dumps(report(),sort_keys=True,separators=(',',':'),allow_nan=False))
