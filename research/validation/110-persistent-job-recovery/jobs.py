"""Bounded offline research recovery, fixed actions only. No arbitrary command execution."""
import sqlite3,json,hashlib,os,sys,re,time,fcntl
from pathlib import Path
from datetime import datetime,timezone
ACTIONS=('recovery-canary','verify-research-evidence')
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(pack(x).encode()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()
def valid_id(s):
 if not isinstance(s,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}',s):raise ValueError('invalid job ID')
 return s
class Jobs:
 def __init__(self,path):
  self.c=sqlite3.connect(path,timeout=5);self.c.execute('pragma synchronous=FULL');self.c.execute('pragma foreign_keys=ON')
  self.c.executescript('''create table if not exists jobs(id text primary key,action text not null,fingerprint text not null,created text not null);create table if not exists steps(id text not null,step integer not null,body text not null,sha text not null,primary key(id,step),foreign key(id) references jobs(id));create trigger if not exists job_no_edit before update on jobs begin select raise(abort,'immutable job');end;create trigger if not exists job_no_delete before delete on jobs begin select raise(abort,'immutable job');end;create trigger if not exists step_no_edit before update on steps begin select raise(abort,'immutable step');end;create trigger if not exists step_no_delete before delete on steps begin select raise(abort,'immutable step');end;''');self.c.commit()
 def close(self):self.c.close()
 def submit(self,id,action):
  valid_id(id)
  if action not in ACTIONS:raise ValueError('unknown action')
  fingerprint=digest([id,action]);self.c.execute('begin immediate')
  try:
   old=self.c.execute('select action,fingerprint from jobs where id=?',(id,)).fetchone()
   if old and old!=(action,fingerprint):raise ValueError('conflicting job')
   if not old:self.c.execute('insert into jobs values(?,?,?,?)',(id,action,fingerprint,stamp()))
   self.c.commit()
  except BaseException:self.c.rollback();raise
  return self.status(id)
 def status(self,id):
  valid_id(id);r=self.c.execute('select action,fingerprint,created from jobs where id=?',(id,)).fetchone()
  if not r:raise ValueError('unknown job')
  a,h,t=r
  if h!=digest([id,a]) or a not in ACTIONS:raise ValueError('job integrity')
  steps=[]
  for i,b,s in self.c.execute('select step,body,sha from steps where id=? order by step',(id,)):
   if i!=len(steps) or i>=3 or digest([id,i,b])!=s:raise ValueError('step integrity')
   steps.append(json.loads(b))
  return {'id':id,'action':a,'created':t,'fingerprint':h,'status':'completed' if len(steps)==3 else 'pending' if not steps else 'checkpointed','completed_steps':len(steps),'steps':steps,'authority':False}
 def checkpoint(self,id,step,body):
  raw=pack(body);h=digest([id,step,raw]);self.c.execute('begin immediate')
  try:
   s=self.status(id);n=s['completed_steps']
   if step<n:
    old=self.c.execute('select body,sha from steps where id=? and step=?',(id,step)).fetchone()
    if old!=(raw,h):raise ValueError('checkpoint conflict')
   elif step==n and step<3:self.c.execute('insert into steps values(?,?,?,?)',(id,step,raw,h))
   else:raise ValueError('checkpoint order')
   self.c.commit()
  except BaseException:self.c.rollback();raise
  return self.status(id)
def run(path,id,stop_after=None):
 # Single worker per database; deterministic steps may be repeated only before commit.
 path=Path(path);lockpath=path.with_suffix('.lock')
 with lockpath.open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:return {'id':id,'status':'worker_busy','authority':False}
  j=Jobs(path)
  try:
   s=j.status(id)
   for i in range(s['completed_steps'],3):
    if s['action']=='recovery-canary':
     if i==1:time.sleep(2)
     body={'stage':i,'result':digest([id,i,'canary']),'authority':False}
    else:
     # Read only, fixed source paths. Snapshot checks, not certification.
     names=('106-multiposition-accounting','107-provider-evidence-adapter','109-model-provenance')
     p=Path('/srv/gdv2-research/validation')/names[i]
     pins=json.loads((p/'snapshot-sha256.json').read_text())
     for name,h in pins.items():
      f=p/name
      if f.resolve()!=f or not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError('source drift')
     body={'stage':i,'snapshot':names[i],'files':len(pins),'digest':digest(pins),'authority':False}
    s=j.checkpoint(id,i,body)
    if stop_after is not None and s['completed_steps']>=stop_after:break
   return s
  finally:j.close()
if __name__=='__main__':
 path,id,op=sys.argv[1:4]
 if op=='run':print(pack(run(path,id)))
 else:
  j=Jobs(path)
  try:print(pack(j.submit(id,sys.argv[4]) if op=='submit' else j.status(id) if op=='status' else (_ for _ in ()).throw(ValueError('invalid operation'))))
  finally:j.close()
