"""Persistent-feature QNE research bridge; native models fail closed without eligible inputs."""
import json,hashlib,time,sys,math
from pathlib import Path
from datetime import datetime,timezone,timedelta
from handoff import snapshot,DB,FEATURES,WINDOWS
from shared_features import Feature
from cycle import digest,atomic,ENGINE
from ml_shadow import REGISTRY,freeze
from neural_fabric import Event
from cycles import commit_cycle
from native_handoff import ProtectedJournal
from regimes import EXPERTS
from fusion import fit_fusion,evaluate
from tiered import archived_days,feature,CUTOFF
H=(5,15,30,60,120)
ROOT=Path('/srv/gdv2-research')
def verify_dependencies():
 p=Path(__file__).with_name('dependencies.json');m=json.loads(p.read_text())
 for n,h in m.items():
  f=ROOT/n
  if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError('dependency changed '+n)
 return digest(m)
def view_digest(q):
 # GD-088 hashes insertion-ordered schema, but atomic serialization sorts keys.
 # Reconstruct only its declared schema; reject extras instead of silently dropping them.
 keys=('session','asof','engine','frames','missing','scope','point_in_time_verified','decision_authority','execution_authority','promotion')
 if set(q)!=set(keys)|{'view_sha256'}:raise ValueError('view schema')
 ordered={k:q[k] for k in keys};frames={}
 for n in ('nifty','vix'):
  for w in WINDOWS:
   k=f'{n}:{w}'
   if k not in q['frames']:continue
   v=q['frames'][k]
   if set(v)!= {'feature','regimes','input_hash','output_hash'} or set(v['feature'])!=set(Feature._fields):raise ValueError('frame schema')
   frames[k]={'feature':{f:v['feature'][f] for f in Feature._fields},'regimes':v['regimes'],'input_hash':v['input_hash'],'output_hash':v['output_hash']}
 if set(frames)!=set(q['frames']):raise ValueError('unknown frame')
 ordered['frames']=frames
 return digest(ordered)
def validate_view(q):
 if q.get('engine')!=ENGINE or q.get('scope')!='retrospective_only' or any(q.get(k) is not False for k in ('point_in_time_verified','decision_authority','execution_authority','promotion')):raise ValueError('feature authority or version')
 if q.get('view_sha256')!=view_digest(q):raise ValueError('feature view hash')
 expected={f'{n}:{w}' for n in ('nifty','vix') for w in WINDOWS};f=q['frames'];missing=q['missing']
 if set(f)&set(missing) or set(f)|set(missing)!=expected or len(missing)!=len(set(missing)):raise ValueError('frame inventory')
 for key,v in f.items():
  if v['feature']['end']>q['asof']:raise ValueError('future frame')
  if any(not isinstance(v[k],str) or len(v[k])!=64 for k in ('input_hash','output_hash')):raise ValueError('feature provenance')
 tags=(f.get('nifty:1',{}).get('regimes') or ['uncertain'])
 if any(t not in EXPERTS for t in tags):raise ValueError('regime tag')
 return {'regimes':tags,'experts':list(dict.fromkeys(e for t in tags for e in EXPERTS[t]))}
def make_view(db,features,day,asof):
 q=snapshot(db,features,day,asof);q['view_sha256']=digest(q);return q
def cycle(j,q,receipt,build,engine=None):
 route=validate_view(q);t=q['asof']
 if type(receipt) is not int or receipt<t:raise ValueError('receipt clock')
 # Persistent index indicators do not satisfy native option-specific typed queries.
 # Route the identical feature context to every interface without inventing inputs.
 results=(engine or freeze({})).evaluate({});assert set(results)==set(REGISTRY)
 cid='qne092-'+digest([q['view_sha256'],build,receipt])[:48];a=datetime.fromtimestamp(t,timezone.utc).isoformat();b=datetime.fromtimestamp(receipt,timezone.utc).isoformat();events=[]
 for k,r in results.items():
  if r.model_id!=k or r.source_sha256!=REGISTRY[k].sha256 or not r.shadow_only or not r.abstained:raise ValueError('native evidence boundary')
  payload={'model_id':k,'name':REGISTRY[k].name,'reason':r.reason,'abstained':True,'fit_sha256':r.fit_sha256,'feature_view_sha256':q['view_sha256'],'context':q,'routing':route,'build_sha256':build,'shadow_only':True,'decision_authority':False,'execution_authority':False}
  events.append(Event(cid+':'+k,'intelligence','ml_shadow',a,b,r.source_sha256,'retrospective',payload))
 committed=commit_cycle(j,cid,events)
 return {'cycle_id':cid,'native_interfaces':len(results),'native_abstentions':sum(r.abstained for r in results.values()),'frames':len(q['frames']),'missing':q['missing'],'routing':route,'feature_view_sha256':q['view_sha256'],'committed':committed,'action':'WAIT','risk_approved':False,'execution_allowed':False,'decision_authority':False,'shadow_only':True,'release_certified':False}
def development_fusion(db,features):
 days=archived_days();models={h:fit_fusion(days,h) for h in H};date=min(set.intersection(*(set(f.model.evaluation_dates) for f in models.values())));i=60;t=int(datetime.fromisoformat(date+'T09:15:00+05:30').timestamp())+(i+1)*60;q=make_view(db,features,date,t)
 # Do not apply legacy fitted models to a different feature definition. Prove their actual prefix prices match canonical archive before reuse.
 import sqlite3
 with sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True) as c:
  rows=c.execute("select end,c from index_bars where series='nifty' and session=? and window=1 and end<=? order by end",(date,t)).fetchall()
 prefix={k:days[date][k] for k in range(i+1)};start=t-(i+1)*60
 if rows!=[(start+(k+1)*60,v) for k,v in prefix.items()]:return {'status':'blocked_canonical_prefix_disagreement','session':date,'authority':False,'promotion':False}
 views={str(h):{'probabilities':f.predict(date,feature(prefix,i)),'fit_sha256':f.fusion_sha256,'scope':'development_only'} for h,f in models.items()}
 return {'status':'development_only','session':date,'asof':t,'feature_view_sha256':q['view_sha256'],'prefix_sha256':digest(prefix),'views':views,'independent_holdout':False,'authority':False,'promotion':False}
def main(out):
 out=Path(out);build=verify_dependencies();q=json.loads(Path('/var/lib/gdv2-test/088-handoff/report.json').read_text())['qne_input'];current=make_view(DB,FEATURES,q['session'],q['asof']);assert current==q
 receipt=int(time.time());j=ProtectedJournal(out/'journal.sqlite3',max_events=100000);t=time.perf_counter()
 try:
  a=cycle(j,q,receipt,build);b=cycle(j,q,receipt,build);assert not b['committed'];cut=datetime.fromtimestamp(receipt,timezone.utc).isoformat();events=list(j.replay(cut));assert len([e for e in events if e['event_id'].startswith(a['cycle_id']+':')])==12
  result={'native_cycle':a,'duplicate_replay_prevented':True,'journal_events':len(events),'native_cycle_seconds':time.perf_counter()-t,'development_fusion':development_fusion(DB,FEATURES),'source_build':build,'execution_authority':False,'release_certified':False};atomic(out/'report.json',result);print(json.dumps(result,sort_keys=True))
 finally:j.close()
if __name__=='__main__':main(sys.argv[1])
