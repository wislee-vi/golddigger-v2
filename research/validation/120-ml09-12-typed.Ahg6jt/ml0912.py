"""Isolated typed fixture and fail-closed actual eligibility for ML09-12."""
from collections import Counter
from dataclasses import asdict,is_dataclass
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from pathlib import Path
import json,re,sqlite3

from ml_shadow import REGISTRY, Development, Query, freeze
MODELS=('ML09','ML10','ML11','ML12')
ROOT=Path('/var/lib')
IST=timezone(timedelta(hours=5,minutes=30))
REQUIREMENTS={
 'ML09':('missing_verified_duration_episodes','reconciled same-contract episode; typed start/end/censoring and availability; matured before frozen UTC-minute cutoff'),
 'ML10':('missing_independent_mistake_adjudication','reviewed lifecycle episode from a trusted independent reviewer; typed taxonomy; matured before frozen UTC-minute cutoff; P&L is not a label'),
 'ML11':('missing_accepted_causal_confidence_fold','independently sourced frozen binary prediction outcomes, immutable issue/feature availability and maturity; 20+ distinct days and 5+ examples per class in both train and calibration'),
 'ML12':('missing_accepted_causal_adaptation_fold','accepted causal binary train/tune evidence, isolated finite feature-mask proposal only, with independent application review'),
}
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return sha256(pack(x).encode()).hexdigest()

def context(value):
 if type(value) is not dict or not {'session','asof','view_sha256'}<=value.keys():raise ValueError('context schema')
 d,t,h=(value[k] for k in ('session','asof','view_sha256'))
 if type(t) is not int or not 0<t<2**40 or type(h) is not str or not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('context clock/pin')
 if datetime.fromtimestamp(t,IST).date().isoformat()!=d:raise ValueError('context session')
 return {'session':d,'asof':t,'view_sha256':h}

def fixture_inputs():
 d,q={},{}
 for k in MODELS:
  m=REGISTRY[k].api
  if k in ('ML09','ML10'):
   rows=[]
   for i in range(12):
    t=i*1440+60
    rows.append(m.Observation(t,t,(i%2,)*5,3+i%2,i%4!=0,t+10,'risk' if i%2 else 'entry'))
   cutoff=12*1440
   d[k]=Development(cutoff,tuple(rows))
   q[k]=Query(cutoff+60,cutoff,(1,)*5)
  else:
   rows=tuple(m.Row(i*m.DAY,((2*(i%2)-1)*.0001,)*5,i*m.DAY+3600,i%2)
      for i in (*range(1,25),*range(28,52)))
   cutoff=54*m.DAY
   d[k]=Development(cutoff,rows,calibration=28*m.DAY)
   q[k]=Query(cutoff+1,cutoff,(.0001,)*5 if k=='ML11' else None)
 return d,q

def fixture_report(queries=None,development=None):
 d,q=fixture_inputs()
 result=freeze(d if development is None else development).evaluate(q if queries is None else queries)
 out={}
 for k in MODELS:
  r=result[k]
  if r.model_id!=k or not r.shadow_only or r.source_sha256!=REGISTRY[k].sha256:raise ValueError('native authority')
  row=asdict(r)
  for n in ('challenger','baseline'):
   if is_dataclass(row[n]):row[n]=asdict(row[n])
  row.update(native_clock=REGISTRY[k].clock,abstained=r.abstained,
             evidence_scope='synthetic_fixture',execution_authority=False,decision_authority=False)
  out[k]=row
 return out

def query(path,fn):
 # Immutable read never creates SQLite journals or accesses uncheckpointed WAL.
 # If the underlying file is changing, classify it unavailable.
 wal=path.with_name(path.name+'-wal')
 if wal.exists() and wal.stat().st_size:raise ValueError('live_write_ahead_log')
 before=path.stat()
 if not path.is_file() or path.is_symlink() or before.st_size>100_000_000:raise ValueError('untrusted_snapshot')
 with sqlite3.connect(path.as_uri()+'?immutable=1&mode=ro',uri=True) as db:
  db.execute('PRAGMA query_only=ON')
  result=fn(db)
 after=path.stat()
 if (before.st_ino,before.st_mtime_ns,before.st_size)!=(after.st_ino,after.st_mtime_ns,after.st_size) or wal.exists() and wal.stat().st_size:
  raise ValueError('snapshot_changed_during_read')
 return result

def observed_forecast(db):
 n,d=db.execute('select count(*),count(distinct day) from predictions').fetchone()
 matured,early,late=db.execute('select count(*), coalesce(sum(o.scored<p.day+(p.target+1)*60+5),0), coalesce(sum(p.issued>=p.day+(p.target+1)*60),0) from predictions p join outcomes o using(id)').fetchone()
 return {'predictions':n,'matched_outcomes':matured,'distinct_sessions':d,'early_outcomes':early,'late_issues':late,
         'typed_five_features_and_accepted_target':False}

def admission(db):
 names={r[0] for r in db.execute("select name from sqlite_master where type='table'")}
 n,days=db.execute('select count(*),count(distinct day) from minutes').fetchone()
 return {'decision_rows':n,'distinct_sessions':days,'table_names':sorted(names),'reconciled_lifecycle_verified':False}

def paired(db):
 n,d=db.execute('select count(*),count(distinct day) from paired').fetchone()
 matured,early,late=db.execute('select count(*),coalesce(sum(j.at<p.day+(p.target+1)*60+5),0),coalesce(sum(p.issued>=p.day+(p.target+1)*60),0) from paired p join judged j using(id)').fetchone()
 return {'paired_predictions':n,'matched_outcomes':matured,'distinct_sessions':d,'early_outcomes':early,'late_issues':late,'registered_native_fold':False}

def sealed_observations(db):
 rows=db.execute('select pin,body from protocol').fetchall()
 if len(rows)!=1:raise ValueError('protocol count')
 pin,raw=rows[0]; p=json.loads(raw)
 if pin!=digest(p) or p.get('authority') is not False or p.get('requirements')!={'sessions':30,'trades':50,'flag_sessions':30}:
  raise ValueError('protocol pin')
 prev='0'*64; counts=Counter()
 for event,raw,previous,h in db.execute('select event,body,prev,sha from observations order by seq'):
  b=json.loads(raw)
  if previous!=prev or h!=digest([pin,event,raw,previous]) or event!=digest(b['record']):raise ValueError('chain pin')
  counts[b['classification']]+=1
  prev=h
 return {'protocol_sha256':pin,'observations':sum(counts.values()),'classifications':dict(counts),'chain_verified':True,
         'eligible_native_training_records':0,'independent_review':False}

def audit_actual():
 sources={
  'paper_admission':(ROOT/'gdv2-paper-admission/admission.sqlite3',admission),
  'index_forecast':(ROOT/'gdv2-desk-forecast/forward.sqlite3',observed_forecast),
  'paired_forecast':(ROOT/'gdv2-desk-forecast/paired.sqlite3',paired),
  'sealed_forward':(ROOT/'gdv2-test/112-forward/forward.sqlite3',sealed_observations),
 }
 out={}
 for name,(path,fn) in sources.items():
  try:out[name]={'status':'checked_read_only',**query(path,fn)}
  except (OSError,sqlite3.Error,ValueError,TypeError,KeyError):out[name]={'status':'unavailable_or_unverified'}
 return out

def evaluate_actual(feature_context,*,check_stores=True):
 """Returns present eligibility only; cannot accept caller-provided labels, reviews or policies."""
 c=context(feature_context)
 audit=audit_actual() if check_stores else {}
 out={}
 for k,(reason,requirement) in REQUIREMENTS.items():
  spec=REGISTRY[k]
  out[k]={'model_id':k,'native_clock':spec.clock,'source_sha256':spec.sha256,'fit_sha256':None,
          'native_as_of':c['asof']//60 if k in ('ML09','ML10') else c['asof'],
          'view_sha256':c['view_sha256'],'session':c['session'],
          'input_consumption':'session_receipt_only','typed_model_input_consumed':False,
          'eligible':False,'abstained':True,'reason':reason,'requirement':requirement,
          'challenger':None,'baseline':None,'shadow_only':True,
          'execution_authority':False,'decision_authority':False}
 return {'scope':'actual_eligibility','session_context':c,'models':out,'source_audit':audit,
         'production_certified':False,'execution_authority':False}

if __name__=='__main__':
 import sys
 if len(sys.argv)==2 and sys.argv[1]=='fixture':
  print(pack({'scope':'synthetic_fixture','models':fixture_report(),'execution_authority':False}))
 elif len(sys.argv)==3 and sys.argv[1]=='actual':
  print(pack(evaluate_actual(json.loads(Path(sys.argv[2]).read_text()))))
 else:raise SystemExit('usage: ml0912.py fixture | actual FEATURE_VIEW.json')
