"""Offline candidate daily handoff and immutable research feature views."""
import hashlib,json,fcntl,time,sys,sqlite3
from pathlib import Path
from bisect import bisect_right
from datetime import datetime,timezone,timedelta
from cycle import run,ro,atomic,ENGINE,verify,V,digest
from shared_features import Feature
from backfill import DB,FEATURES,OUT,DEPS
WINDOWS=(1,3,5,15,30,60,120,375)
IST=timezone(timedelta(hours=5,minutes=30))
def snapshot(db,features,day,asof):
 if type(asof) is not int or datetime.fromtimestamp(asof,IST).date().isoformat()!=day:raise ValueError('invalid session clock')
 frames={};missing=[]
 with ro(db) as c,ro(features) as f:
  c.execute('begin');f.execute('begin')
  for n in ('nifty','vix'):
   for w in WINDOWS:
    key=f'{n}:{w}';rows=c.execute('select start,end,o,h,l,c from index_bars where series=? and session=? and window=? order by start',(n,day,w)).fetchall()
    if not rows:missing.append(key);continue
    h=digest(rows);r=f.execute('select p.output_hash,p.payload from latest l join partitions p using(series,session,window,engine,input_hash) where l.series=? and l.session=? and l.window=? and l.engine=? and l.input_hash=?',(n,day,w,ENGINE,h)).fetchone()
    if not r or hashlib.sha256(r[1].encode()).hexdigest()!=r[0]:raise ValueError('stale or corrupt partition '+key)
    doc=json.loads(r[1]);a=doc['features'];i=bisect_right([x[0] for x in a],asof)-1
    if i<0:missing.append(key);continue
    frames[key]={'feature':dict(zip(Feature._fields,a[i])),'regimes':doc['regimes'][i] if doc['regimes'] else None,'input_hash':h,'output_hash':r[0]}
 return {'session':day,'asof':asof,'engine':ENGINE,'frames':frames,'missing':missing,'scope':'retrospective_only','point_in_time_verified':False,'decision_authority':False,'execution_authority':False,'promotion':False}
def handoff(db,features,out,report,step=run):
 with (out/'backfill.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  r=step(db,features,out,batch=8)
  if r['status']!='research_checks_passed' or r['release_certified']:raise ValueError('upstream checks failed')
  cp=json.loads((out/'checkpoint.json').read_text());day=cp['latest'];ts=int(datetime.fromisoformat(day+'T15:30:00+05:30').timestamp());q=snapshot(db,features,day,ts);q['view_sha256']=digest(q)
  result={'cycle':r,'qne_input':q,'release_certified':False,'ai_calls':0};atomic(report,result);return result
if __name__=='__main__':
 for d in (*DEPS,'086-continuous-backfill','088-daily-qne-handoff'):verify(V/d)
 r=handoff(DB,FEATURES,OUT,Path(sys.argv[1]));print(json.dumps({'sessions':r['cycle']['sessions_completed'],'remaining':r['cycle']['sessions_remaining'],'frames':len(r['qne_input']['frames']),'missing':r['qne_input']['missing'],'seconds':r['cycle']['seconds'],'view_sha256':r['qne_input']['view_sha256'],'release_certified':False}))
