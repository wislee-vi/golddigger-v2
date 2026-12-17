"""Transactional daily append to an isolated working copy of the 082 standard schema."""
import sqlite3,hashlib,json,fcntl,time,os,sys
from pathlib import Path
from cache import ROOT,WINDOWS,aggregate,start,read,validate_ohlc
BASE=Path('/var/lib/gdv2-test/082-normalized/history.sqlite3')
def connect_ro(p):return sqlite3.connect(Path(p).resolve().as_uri()+'?mode=ro',uri=True)
def merge(db,root=ROOT):
 db,root=Path(db),Path(root);m,mhash=read(root/'manifest.json');days=sorted(m['sessions']);assert days and m['count']==len(days)
 with (db.parent/'.increment.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);c=sqlite3.connect(db)
  try:
   c.execute('BEGIN IMMEDIATE');meta=dict(c.execute('select key,value from metadata'));assert json.loads(meta['schema'])=='gdv2-standard-082-v1';known=dict(c.execute('select path,sha256 from source'));expected={};delta=[]
   for d in days:
    for n in ('nifty','vix'):
     x=m['sessions'][d]['series'][n];rel=f'sessions/{d}/{n}.json';assert x['path']==rel and x['rows']==375;p=str(root/rel);expected[p]=x['sha256']
     if p in known:
      if known[p]!=x['sha256']:raise ValueError('sealed source revision')
     else:delta.append((n,d,p,x['sha256']))
   if any(p.startswith(str(root/'sessions')+'/') and p not in expected for p in known):raise ValueError('source manifest regression')
   added=overlap=conflicts=derived=0;affected=set()
   for n,d,p,h in delta:
    doc,_=read(Path(p),h);rows=doc['rows'];st=start(d)
    if doc.get('series')!=n or doc.get('session')!=d or [r[0] for r in rows]!=list(range(st,st+22500,60)):raise ValueError('session shape')
    sid=c.execute('insert into source(path,sha256) values(?,?)',(p,h)).lastrowid
    for t,*px in rows:
     validate_ohlc(px);old=c.execute('select o,h,l,c from index_bars where series=? and session=? and window=1 and start=?',(n,d,t)).fetchone();c.execute('insert into index_observations values(?,?,?,?,?,?,?,?,?,?)',(sid,n,d,1,t,*px,'regular'))
     if old:
      overlap+=1
      if old!=tuple(px):conflicts+=1;c.execute('insert into issues values(?,?,?)',(sid,str(t),'archive_daily_ohlc_disagreement'))
     else:c.execute('insert into index_bars values(?,?,?,?,?,?,?,?,?,?,?)',(n,d,1,t,t+60,*px,sid,'regular'));added+=1;affected.add((n,d))
   for n,d in sorted(affected):
    rows=c.execute('select start,o,h,l,c,source_id from index_bars where series=? and session=? and window=1 order by start',(n,d)).fetchall();by={r[0]:r for r in rows};st=start(d);c.execute('delete from index_bars where series=? and session=? and window>1',(n,d));out=[]
    for w in WINDOWS[1:]:
     for t in range(st,st+22500-w*60+1,w*60):
      keys=range(t,t+w*60,60)
      if not all(k in by for k in keys):continue
      chunk=[by[k] for k in keys];r=next(aggregate([x[:5] for x in chunk],w));ids={x[-1] for x in chunk};out.append((n,d,w,*r,next(iter(ids)) if len(ids)==1 else None,'derived_complete'))
    c.executemany('insert into index_bars values(?,?,?,?,?,?,?,?,?,?,?)',out);derived+=len(out);c.execute('insert or replace into coverage values(?,?,?,?,?)',(n,d,len(rows),375,'complete' if len(rows)==375 else 'partial'))
   if hashlib.sha256((root/'manifest.json').read_bytes()).hexdigest()!=mhash:raise ValueError('manifest changed during merge')
   if delta:c.execute('insert or replace into metadata values(?,?)',('last_increment',json.dumps(dict(manifest_sha256=mhash,added=added,overlap=overlap,conflicts=conflicts,derived=derived))))
   c.commit();return dict(sources_added=len(delta),minute_rows_added=added,overlap=overlap,conflicts=conflicts,derived_rows=derived,affected=sorted(affected),ai_calls=0)
  except BaseException:c.rollback();raise
  finally:c.close()
if __name__=='__main__':
 t=time.perf_counter();r=merge(Path(sys.argv[1]));r['seconds']=time.perf_counter()-t;print(json.dumps(r))
