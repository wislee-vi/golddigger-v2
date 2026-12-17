"""Resumable local research workflow. No production, model promotion or orders."""
import sqlite3,hashlib,json,fcntl,os,time,sys,tempfile,subprocess
from pathlib import Path
from increment import merge,ROOT
from partitions import Store,ENGINE,digest
from planner import ready
from quality import summarize
from dispatcher import verify as strict_verify
V=Path('/srv/gdv2-research/validation')
# Exact legacy operational marker: not a general exception for hidden files.
EVENT_MARKERS={'059-regime-router':('209762eb937bbe2b092bbc024a1679cbd2ef72ba931c2915af807643aa4ef695','ed1a545bb85e55816bbf9566b028b2a0bc456b88f49f6f266c0401048824194b')}
def verify(p):
 p=Path(p)
 if p.name not in EVENT_MARKERS:return strict_verify(p)
 manifest_hash,marker_hash=EVENT_MARKERS[p.name];m=p/'snapshot-sha256.json';marker=p/'.event-ready'
 if m.is_symlink() or marker.is_symlink() or not marker.is_file():raise ValueError('registered event marker missing or unsafe')
 if hashlib.sha256(m.read_bytes()).hexdigest()!=manifest_hash or hashlib.sha256(marker.read_bytes()).hexdigest()!=marker_hash:raise ValueError('registered manifest or marker hash mismatch')
 files=json.loads(m.read_text());actual={str(x.relative_to(p)) for x in p.rglob('*') if x.is_file() or x.is_symlink()}
 if actual!=set(files)|{'snapshot-sha256.json','.event-ready'}:raise ValueError('unexpected snapshot files')
 for name,h in files.items():
  f=p/name
  if f.is_symlink() or not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError('snapshot hash mismatch')
 return manifest_hash

JOBS={'083-canonical-daily-increment':('082r2-historical-normalization','077-sorted-research-cache'),'084-persistent-feature-partitions':('081-shared-causal-indicators','077-sorted-research-cache','078-incremental-memory-cache','059-regime-router')}
def atomic(p,obj):
 fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.checkpoint-')
 try:
  with os.fdopen(fd,'w') as f:json.dump(obj,f,sort_keys=True);f.flush();os.fsync(f.fileno())
  os.replace(tmp,p);d=os.open(p.parent,os.O_DIRECTORY);os.fsync(d);os.close(d)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def ro(p):return sqlite3.connect(Path(p).resolve().as_uri()+'?mode=ro',uri=True)
def required(db,day):
 with ro(db) as c:
  result=[]
  for n in ('nifty','vix'):
   for w in (1,3,5,15,30,60,120,375):
    rows=c.execute('select start,end,o,h,l,c from index_bars where series=? and session=? and window=? order by start',(n,day,w)).fetchall()
    if rows:result.append((n,w,digest(rows)))
  return result
def validate(store,day,req):
 for n,w,h in req:
  row=store.c.execute('select p.output_hash,p.payload from latest l join partitions p using(series,session,window,engine,input_hash) where l.series=? and l.session=? and l.window=? and l.engine=? and l.input_hash=?',(n,day,w,ENGINE,h)).fetchone()
  if not row or hashlib.sha256(row[1].encode()).hexdigest()!=row[0]:raise ValueError('missing or corrupt feature partition')
 return len(req)
def checks(out):
 results={};tasks=[dict(id=j,state='queued',deps=[],priority=i) for i,j in enumerate(JOBS)]
 while ready(tasks,limit=1):
  j=ready(tasks,limit=1)[0];t=next(t for t in tasks if t['id']==j);p=V/j;deps=JOBS[j];hashes={k:verify(V/k) for k in (j,*deps)};env=dict(PATH='/usr/bin:/bin',PYTHONPATH=':'.join(str(V/k) for k in (j,*deps)),PYTHONDONTWRITEBYTECODE='1');r=subprocess.run(['/usr/bin/python3','-B','-m','unittest','discover','-s','tests','-v'],cwd=p,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45);log=r.stdout.decode(errors='replace');res=summarize(log,r.returncode);res['hashes']=hashes;results[j]=res;t['state']='accepted' if res['status']=='PASS' else 'failed';(out/(j+'.log')).write_text(log)
 if any(x['status']!='PASS' for x in results.values()):raise ValueError('component regression failed')
 return results
def run(db,features,out,root=ROOT,batch=8,check=checks,fail_after_merge=False):
 db,features,out,root=map(Path,(db,features,out,root));out.mkdir(parents=True,exist_ok=True);assert 1<=batch<=32
 with (out/'cycle.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);t=time.perf_counter();p=out/'checkpoint.json';state=json.loads(p.read_text()) if p.exists() else {'engine':ENGINE,'done':{},'runs':0};assert state['engine']==ENGINE;state['runs']+=1;state['status']='running';atomic(p,state)
  try:
   m=merge(db,root);state['merge']=m;atomic(p,state)
   if fail_after_merge:raise RuntimeError('synthetic interrupted handoff')
   with ro(db) as c:days=sorted({r[0] for r in c.execute('select session from coverage')});latest=days[-1]
   affected={d for _,d in m['affected']};pending=[d for d in days if d not in state['done']];queue=list(dict.fromkeys([latest]+sorted(affected)+pending))[:batch];s=Store(db,features);built=reused=records=0
   try:
    for d in queue:
     req=required(db,d);h=digest(req)
     if state['done'].get(d)==h:validate(s,d,req);continue
     r=s.materialize(d);validate(s,d,req);built+=r['built'];reused+=r['reused'];records+=r['records'];state['done'][d]=h;atomic(p,state)
   finally:s.close()
   evidence=check(out);state.pop('error',None);state.update(status='research_checks_passed',remaining=len(set(days)-set(state['done'])),latest=latest,release_certified=False,execution_authority=False);atomic(p,state);report=dict(status=state['status'],runs=state['runs'],sessions_completed=len(state['done']),sessions_remaining=state['remaining'],built=built,reused=reused,records=records,merge=m,tests=evidence,seconds=time.perf_counter()-t,ai_calls=0,release_certified=False);atomic(out/'report.json',report);return report
  except BaseException as e:state.update(status='failed',error=str(e),release_certified=False);atomic(p,state);raise
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:4],batch=int(sys.argv[4]) if len(sys.argv)>4 else 8)))
