"""Fixed local regression allowlist; no network, AI, arbitrary shell or deployment."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
from planner import ready
from quality import summarize
V=Path('/srv/gdv2-research/validation')
TASKS={'077-sorted-research-cache':(), '078-incremental-memory-cache':('077-sorted-research-cache',), '079-daily-data-machine':('077-sorted-research-cache','078-incremental-memory-cache')}
DEPS={'077-sorted-research-cache':(), '078-incremental-memory-cache':('077-sorted-research-cache',), '079-daily-data-machine':('077-sorted-research-cache','078-incremental-memory-cache')}
def verify(p):
 m=json.loads((p/'snapshot-sha256.json').read_text());actual={str(x.relative_to(p)) for x in p.rglob('*') if x.is_file()};assert actual==set(m)|{'snapshot-sha256.json'},'unexpected snapshot files'
 for f,h in m.items():
  if hashlib.sha256((p/f).read_bytes()).hexdigest()!=h:raise ValueError('snapshot hash mismatch')
 return hashlib.sha256((p/'snapshot-sha256.json').read_bytes()).hexdigest()
def dispatch(out):
 out=Path(out);out.mkdir(parents=True,exist_ok=False);tasks=[dict(id=j,state='queued',deps=list(d),priority=i) for i,(j,d) in enumerate(TASKS.items())];results={}
 while True:
  jobs=ready(tasks,limit=1)
  if not jobs:break
  j=jobs[0];t=next(x for x in tasks if x['id']==j);p=V/j;h=verify(p); deps={d:verify(V/d) for d in DEPS[j]};env=dict(PATH='/usr/bin:/bin',PYTHONPATH=':'.join([str(p)]+[str(V/d) for d in DEPS[j]]),PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1');start=time.perf_counter()
  try:
   r=subprocess.run(['/usr/bin/python3','-B','-m','unittest','discover','-s','tests','-v'],cwd=p,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45);log=r.stdout.decode(errors='replace');rc=r.returncode
  except subprocess.TimeoutExpired as e:log=(e.stdout or b'').decode(errors='replace')+'\nTIMEOUT';rc=124
  (out/(j+'.log')).write_text(log);result=summarize(log,rc);result.update(seconds=time.perf_counter()-start,snapshot=h,dependencies=deps);results[j]=result;t['state']='accepted' if result['status']=='PASS' else 'failed'
 report={'results':results,'blocked':[t['id'] for t in tasks if t['state']=='queued'],'ai_calls':0,'release_certified':False};(out/'report.json').write_text(json.dumps(report,indent=2));return report
if __name__=='__main__':
 r=dispatch(sys.argv[1]);print(json.dumps(r));sys.exit(0 if not r['blocked'] and all(x['status']=='PASS' for x in r['results'].values()) else 1)
