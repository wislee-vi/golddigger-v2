"""Persistent content-addressed research features; no training, network or execution authority."""
import hashlib,json,sqlite3,sys,time,fcntl
from pathlib import Path
from bisect import bisect_right
from shared_features import compute,Feature,VERSION
from regimes import select
from cache import WINDOWS
ENGINE=hashlib.sha256(Path(sys.modules[compute.__module__].__file__).read_bytes()+Path(sys.modules[select.__module__].__file__).read_bytes()+Path(__file__).read_bytes()).hexdigest()
def pack(x):return json.dumps(x,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(pack(x).encode()).hexdigest()
class Store:
 def __init__(self,db,features):
  self.db=Path(db);self.features=Path(features);self.c=sqlite3.connect(self.features);self.c.execute('pragma journal_mode=DELETE');self.c.execute('pragma synchronous=FULL');self.c.executescript('create table if not exists partitions(series text,session text,window integer,engine text,input_hash text,output_hash text,payload text,primary key(series,session,window,engine,input_hash)) without rowid;create table if not exists latest(series text,session text,window integer,engine text,input_hash text,primary key(series,session,window,engine)) without rowid;');self.c.commit();self.hot={}
 def close(self):self.c.close()
 def materialize(self,day):
  with (self.features.parent/'.feature.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);src=sqlite3.connect(self.db.resolve().as_uri()+'?mode=ro',uri=True);src.execute('begin');built=reused=count=0
   try:
    groups=[(n,w) for n in ('nifty','vix') for w in WINDOWS if src.execute('select 1 from index_bars where series=? and session=? and window=? limit 1',(n,day,w)).fetchone()]
    # Source index has series first: query known series and windows directly for efficient session reads.
    if not groups:raise ValueError('missing session')
    self.c.execute('begin immediate')
    for n,w in groups:
     rows=src.execute('select start,end,o,h,l,c from index_bars where series=? and session=? and window=? order by start',(n,day,w)).fetchall();h=digest(rows);key=(n,day,w,ENGINE,h);old=self.c.execute('select output_hash,payload from partitions where series=? and session=? and window=? and engine=? and input_hash=?',key).fetchone()
     if old:
      if hashlib.sha256(old[1].encode()).hexdigest()!=old[0]:raise ValueError('feature partition integrity')
      reused+=1
     else:
      # Reset on gaps: indicators never bridge missing bars.
      segments=[];last=None
      for row in rows:
       if last!=row[0]:segments.append([])
       segments[-1].append(row);last=row[1]
      records=[];routes=[]
      for segment in segments:
       records.extend(compute(segment));closes=[r[-1] for r in segment]
       if w==1:routes.extend(select(closes[max(0,i-60):i+1])['regimes'] for i in range(len(closes)))
      payload=pack({'features':records,'regimes':routes});self.c.execute('insert into partitions values(?,?,?,?,?,?,?)',(*key,hashlib.sha256(payload.encode()).hexdigest(),payload));built+=1
     self.c.execute('insert or replace into latest values(?,?,?,?,?)',key);count+=len(rows)
    self.c.commit();self.hot.clear();return dict(session=day,built=built,reused=reused,records=count,ai_calls=0,execution_authority=False)
   except BaseException:self.c.rollback();raise
   finally:src.close()
 def query(self,n,d,w,asof):
  key=(n,d,w,ENGINE);row=self.c.execute('select p.input_hash,p.output_hash,p.payload from latest l join partitions p using(series,session,window,engine,input_hash) where l.series=? and l.session=? and l.window=? and l.engine=?',key).fetchone()
  if row is None:raise KeyError(key)
  h,oh,payload=row;hk=(*key,h,oh)
  if hk not in self.hot:
   if hashlib.sha256(payload.encode()).hexdigest()!=oh:raise ValueError('feature partition integrity')
   doc=json.loads(payload);f=doc['features'];self.hot[hk]=([x[0] for x in f],f,doc['regimes'])
   if len(self.hot)>32:self.hot.pop(next(iter(self.hot)))
  ends,f,routes=self.hot[hk];i=bisect_right(ends,asof)
  if not i:return None
  return dict(feature=dict(zip(Feature._fields,f[i-1])),regimes=routes[i-1] if routes else None,input_hash=h,engine=ENGINE,mode='retrospective',point_in_time_verified=False,execution_authority=False)
if __name__=='__main__':
 s=Store(sys.argv[1],sys.argv[2]);t=time.perf_counter();r=s.materialize(sys.argv[3]);r['seconds']=time.perf_counter()-t;print(pack(r));s.close()
