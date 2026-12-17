"""Rebuild a development model from pinned sources. Never train on sealed holdout."""
import hashlib,json,sys,platform,time
from pathlib import Path
from fusion import fit_fusion,evaluate
from tiered import archived_days,examples,digest,CUTOFF
BASE=Path('/srv/gdv2-research')
def pins():
 m=json.loads(Path(__file__).with_name('dependencies.json').read_text())
 for n,h in m.items():
  p=BASE/n
  if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('dependency changed '+n)
 return m
def rebuild(h=5):
 p=pins();days=archived_days();f=fit_fusion(days,h);m=f.model;tr,ca,ev=map(list,(m.training_dates,m.calibration_dates,m.evaluation_dates))
 if not max(tr)<min(ca)<=max(ca)<min(ev)<=max(ev)<CUTOFF:raise ValueError('split leakage')
 return {'horizon':h,'cutoff':CUTOFF,'data_sha256':digest(days),'training_sha256':digest(examples(days,tr,h,m.task)),'calibration_sha256':digest(examples(days,ca,h,m.task)),'evaluation_sha256':digest(examples(days,ev,h,m.task)),'splits':{'train':tr,'calibration':ca,'development_evaluation':ev},'fit_sha256':m.fit_sha256,'fusion_sha256':f.fusion_sha256,'temperature':f.temperature,'weight':f.weight,'dependency_sha256':digest(p),'python':sys.version,'platform':platform.machine(),'metrics':evaluate(f,days),'independent_holdout':False,'authority':False,'promotion':False}
if __name__=='__main__':
 t=time.monotonic();a=rebuild();b=rebuild();assert a==b,'nondeterministic model';print(json.dumps({'reproduction_exact':True,'seconds':time.monotonic()-t,'manifest':a},sort_keys=True,allow_nan=False))
