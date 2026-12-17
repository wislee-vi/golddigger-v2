"""Immutable retrospective research cache; no quote, training or order authority."""
import hashlib,json,math,sqlite3,sys,time
from pathlib import Path
from datetime import datetime,time as clock,date
from zoneinfo import ZoneInfo
from collections import defaultdict
IST=ZoneInfo('Asia/Kolkata'); WINDOWS=(1,3,5,15,30,60,120,375)
ROOT=Path('/var/lib/gdv2-index-replay-cycle'); OPTIONS=Path('/srv/gdv2-research/inputs/observed-options/candles.json')
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,h=None):
 b=p.read_bytes(); actual=sha(b)
 if h is not None and h!=actual:raise ValueError('source hash mismatch')
 return json.loads(b),actual
def start(d):return int(datetime.combine(date.fromisoformat(d),clock(9,15),IST).timestamp())
def validate_ohlc(x):
 if len(x)!=4 or not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in x) or not x[2]<=min(x[0],x[3])<=max(x[0],x[3])<=x[1]:raise ValueError('invalid OHLC')
def aggregate(rows,w):
 for i in range(0,len(rows)-w+1,w):
  part=rows[i:i+w]; yield (part[0][0],part[-1][0]+60,part[0][1],max(r[2] for r in part),min(r[3] for r in part),part[-1][4])
def build(output,root=ROOT,options=OPTIONS):
 if output.exists():raise FileExistsError(output)
 m,mhash=read(root/'manifest.json'); source={}; count=0; aggs=0
 db=sqlite3.connect(output)
 try:
  db.executescript('CREATE TABLE bars(series TEXT,session TEXT,window INTEGER,start INTEGER,end INTEGER,o REAL,h REAL,l REAL,c REAL,PRIMARY KEY(series,session,window,start)) WITHOUT ROWID; CREATE TABLE options(session TEXT,expiry TEXT,strike REAL,side TEXT,lot INTEGER,start INTEGER,o REAL,h REAL,l REAL,c REAL,PRIMARY KEY(session,expiry,strike,side,lot,start)) WITHOUT ROWID; CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);')
  for day,meta in sorted(m['sessions'].items()):
   for name in ('nifty','vix'):
    info=meta['series'][name]; expected=f'sessions/{day}/{name}.json'
    if info['path']!=expected:raise ValueError('unexpected source path')
    doc,h=read(root/expected,info['sha256']); rows=doc['rows']; st=start(day)
    if [r[0] for r in rows]!=list(range(st,st+375*60,60)):raise ValueError('incomplete or unsorted session')
    for row in rows:validate_ohlc(row[1:])
    source[expected]=h; count+=len(rows)
    for w in WINDOWS:
     items=[(name,day,w,*r) for r in aggregate(rows,w)];db.executemany('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?)',items);aggs+=len(items)
  om,_=read(options.parent/'manifest.json'); doc,oh=read(options,om['snapshot_sha256']); oc=0
  if doc['columns']!=['session','bar_start_epoch','provisional_expiry','strike','side','lot','open','high','low','close']:raise ValueError('option schema')
  for d,t,e,k,s,lot,*px in doc['rows']:
   validate_ohlc(px); st=start(d)
   if type(t)is not int or t%60 or not st<=t<st+375*60 or s not in ('CALL','PUT') or type(lot)is not int or lot<=0 or not math.isfinite(k) or k<=0 or date.fromisoformat(e)<date.fromisoformat(d):raise ValueError('option row')
   db.execute('INSERT INTO options VALUES(?,?,?,?,?,?,?,?,?,?)',(d,e,k,s,lot,t,*px));oc+=1
  meta=dict(mode='retrospective_research_only',point_in_time_verified=False,execution_authority=False,option_identity='provisional',manifest_sha256=mhash,option_sha256=oh,source_hashes=source,sessions=len(m['sessions']),first=min(m['sessions']),last=max(m['sessions']),raw_index_rows=count,aggregated_rows=aggs,option_rows=oc,windows=list(WINDOWS),split_policy='not assigned; preserve separately approved prospective holdout; no automatic training')
  db.executemany('INSERT INTO metadata VALUES(?,?)',[(k,json.dumps(v,sort_keys=True)) for k,v in meta.items()]);db.commit();return meta
 except BaseException:
  db.close();output.unlink(missing_ok=True);raise
 finally:db.close()
def query(db,series,session,w,asof):
 return db.execute('SELECT start,end,o,h,l,c FROM bars WHERE series=? AND session=? AND window=? AND end<=? ORDER BY start',(series,session,w,asof)).fetchall()
if __name__=='__main__':
 t=time.perf_counter(); m=build(Path(sys.argv[1])); print(json.dumps({k:v for k,v in m.items() if k!='source_hashes'},sort_keys=True));print('build_seconds',round(time.perf_counter()-t,3))
