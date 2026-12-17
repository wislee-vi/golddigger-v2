"""Immutable research lineage and exact GD104 reconstruction; no promotion."""
import hashlib,json,os,sys,platform,importlib.metadata as md,sqlite3,math
from pathlib import Path

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def file_hash(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def verify(base,pins):
 base=Path(base).resolve()
 if not pins:raise ValueError('empty pins')
 for name,h in pins.items():
  p=base/name
  if Path(name).is_absolute() or '..' in Path(name).parts or p.resolve()!=p or not p.is_file() or file_hash(p)!=h:raise ValueError('pin mismatch: '+name)
 return True
def split_manifest(tr,ca,ev):
 parts=(tr,ca,ev);times=[]
 for rows in parts:
  if not rows:raise ValueError('empty split')
  ts=[r['t'] for r in rows];ms=[r['matured'] for r in rows]
  if ts!=sorted(set(ts)) or any(m<=t for m,t in zip(ms,ts)):raise ValueError('invalid chronology')
  times.append((min(ts),max(ms)))
 if times[0][1]+30>=times[1][0] or times[1][1]+30>=times[2][0]:raise ValueError('embargo violation')
 return {name:{'rows':len(r),'first':r[0]['day'],'last':r[-1]['day'],'sha256':digest(r)} for name,r in zip(('train','calibration','development_evaluation'),parts)}
def same_result(old,new):
 if digest(old)!=digest(new):raise ValueError('recorded model or prediction mismatch')
 return True
def runtime():
 return {'python':sys.version,'executable':str(Path(sys.executable).resolve()),'executable_sha256':file_hash(Path(sys.executable).resolve()),'machine':platform.machine(),'platform':platform.platform(),'sqlite':sqlite3.sqlite_version,'packages':{k:md.version(k) for k in ('numpy','scipy','scikit-learn','joblib','threadpoolctl')},'threads':{k:os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')}}
def rebuild():
 from intraday import collect,splits
 from research import run,arrays
 from probability import fit,CLASSES
 from tiered import digest as original_digest
 import numpy as np
 home=Path(__file__).parent;root=Path('/srv/gdv2-research');pins=json.loads((home/'dependencies.json').read_text());verify(root,pins)
 ref=Path('/var/lib/gdv2-test/104-probability/report.json');expected=json.loads((home/'reference.json').read_text())
 if file_hash(ref)!=expected['report_sha256']:raise ValueError('reference report drift')
 old=json.loads(ref.read_text());g,paired,skips=collect()
 if original_digest(g)!=old['data_sha256']:raise ValueError('training archive drift')
 manifests=[];states=[]
 for tr,ca,ev in splits(g):
  manifests.append(split_manifest(tr,ca,ev));x,y,_=arrays(tr);c,v,_=arrays(ca);mt=y!=1;mc=v!=1
  models=(fit(x,y,c,v,3),fit(x[:,5:],mt.astype(int),c[:,5:],mc.astype(int),2),fit(x[mt],(y[mt]==2).astype(int),c[mc],(v[mc]==2).astype(int),2))
  state=[a.__dict__ for a in models];states.append({'first_eval':ev[0]['day'],'state':state,'original_state_sha256':original_digest(state)})
 result=run(g);same_result(old['result'],result)
 if [s['original_state_sha256'] for s in states]!=[s['state_sha256'] for s in old['result']['fits']]:raise ValueError('state mismatch')
 verify(root,pins)
 return {'scope':'GD104 retrospective reconstruction only','source_pins':pins,'reference_sha256':expected['report_sha256'],'data_sha256':old['data_sha256'],'data_sessions':len(g),'skips':skips,'folds':manifests,'model_states':states,'result_sha256':digest(result),'predictions_exact':True,'model_states_exact':True,'runtime':runtime(),'historical_champion_verified':False,'independent_holdout':False,'execution_authority':False,'production_certified':False}
if __name__=='__main__':print(canonical(rebuild()))
