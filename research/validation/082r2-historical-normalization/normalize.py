"""Offline source-preserving normalization. No execution or model authority."""
import csv,json,lzma,sqlite3,math,hashlib,sys,os,time
from pathlib import Path
from collections import Counter
from datetime import datetime,date
from zoneinfo import ZoneInfo
from cache import ROOT,WINDOWS,aggregate,start,read,validate_ohlc
IST=ZoneInfo('Asia/Kolkata'); SRC=Path('/srv/gdv2-research/inputs/history-082'); RECENT=Path('/var/lib/gdv2-test/077-cache/research.sqlite3')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def valid(x):
 try:validate_ohlc(x);return True
 except (ValueError,TypeError):return False
def session(t):return datetime.fromtimestamp(t,IST).date().isoformat()
def index_status(t,w,px):
 day=session(t);st=start(day)
 if not valid(px):return 'invalid_ohlc'
 if t%60:return 'off_minute'
 return 'regular' if st<=t and t+w*60<=st+22500 and (t-st)%(w*60)==0 else 'outside_regular'
def num(x):
 try:v=float(x);return v if math.isfinite(v) else None
 except (ValueError,TypeError):return None
def verify(src):
 m={f[2:]:h for h,f in (line.split(maxsplit=1) for line in (src/'MANIFEST.sha256').read_text().splitlines()) if f.startswith(('./dhan/','./nse/'))};assert set(m)=={str(p.relative_to(src)) for p in src.glob('*/*.xz')};assert all(sha(src/f)==h for f,h in m.items());return m
def schema(c):
 c.executescript('''CREATE TABLE source(id INTEGER PRIMARY KEY,path TEXT UNIQUE,sha256 TEXT); CREATE TABLE index_bars(series TEXT,session TEXT,window INTEGER,start INTEGER,end INTEGER,o REAL,h REAL,l REAL,c REAL,source_id INTEGER,status TEXT,PRIMARY KEY(series,session,window,start)) WITHOUT ROWID; CREATE TABLE index_observations(source_id INTEGER,series TEXT,session TEXT,window INTEGER,start INTEGER,o REAL,h REAL,l REAL,c REAL,status TEXT,PRIMARY KEY(source_id,series,window,start)) WITHOUT ROWID; CREATE TABLE coverage(series TEXT,session TEXT,regular_count INTEGER,expected_count INTEGER,status TEXT,PRIMARY KEY(series,session)) WITHOUT ROWID; CREATE TABLE option_observations(source_id INTEGER,request_no INTEGER,row_no INTEGER,session TEXT,window INTEGER,start INTEGER,end INTEGER,expiry TEXT,strike REAL,side TEXT,lot INTEGER,o REAL,h REAL,l REAL,c REAL,volume REAL,oi REAL,iv REAL,spot REAL,rolling_code INTEGER,strike_offset INTEGER,status TEXT,PRIMARY KEY(source_id,request_no,side,row_no)) WITHOUT ROWID; CREATE TABLE derivatives_daily(source_id INTEGER,row_no INTEGER,session TEXT,expiry TEXT,strike REAL,side TEXT,instrument_type TEXT,lot INTEGER,o REAL,h REAL,l REAL,c REAL,volume REAL,oi REAL,oi_change REAL,spot REAL,status TEXT,PRIMARY KEY(source_id,row_no)) WITHOUT ROWID; CREATE TABLE issues(source_id INTEGER,record_key TEXT,reason TEXT); CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);''')
def source(c,p,h):return c.execute('insert into source(path,sha256) values(?,?)',(str(p),h)).lastrowid
def index_archive(c,src,m,stats):
 for n in ('nifty','vix'):
  for w in (1,5):
   f=f'dhan/{n}_{w}m.json.xz';sid=source(c,f,m[f]);
   with lzma.open(src/f,'rt') as fh:d=json.load(fh)
   cols=[d[k] for k in ('timestamp','open','high','low','close')];assert len({len(x) for x in cols})==1;last=-1;batch=[]
   for t,*px in zip(*cols):
    assert type(t) is int and t>last;last=t;day=session(t);status=index_status(t,w,px);batch.append((sid,n,day,w,t,*px,status));stats[f]+=1;stats['index_'+status]+=1
    if len(batch)>=10000:c.executemany('insert into index_observations values(?,?,?,?,?,?,?,?,?,?)',batch);batch.clear()
   c.executemany('insert into index_observations values(?,?,?,?,?,?,?,?,?,?)',batch);c.commit()
   if w==1:c.execute("insert into index_bars select series,session,window,start,start+60,o,h,l,c,source_id,status from index_observations where source_id=? and status='regular'",(sid,));c.commit()
def daily_merge(c,stats):
 m,mh=read(ROOT/'manifest.json');
 for day,x in sorted(m['sessions'].items()):
  for n in ('nifty','vix'):
   meta=x['series'][n];p=ROOT/meta['path'];d,h=read(p,meta['sha256']);rows=d['rows'];st=start(day);assert [r[0] for r in rows]==list(range(st,st+22500,60));sid=source(c,p,h)
   for t,*px in rows:
    validate_ohlc(px);old=c.execute('select o,h,l,c from index_bars where series=? and session=? and window=1 and start=?',(n,day,t)).fetchone();stats['daily_overlap' if old else 'daily_new']+=1
    if old and tuple(px)!=old:stats['daily_conflict']+=1;c.execute('insert into issues values(?,?,?)',(sid,str(t),'archive_daily_ohlc_disagreement'))
    c.execute('insert into index_observations values(?,?,?,?,?,?,?,?,?,?)',(sid,n,day,1,t,*px,'regular'))
    if not old:c.execute('insert into index_bars values(?,?,?,?,?,?,?,?,?,?,?)',(n,day,1,t,t+60,*px,sid,'regular'))
 c.commit()
def resample(c,stats):
 keys=c.execute('select series,session,count(*) from index_bars where window=1 group by series,session').fetchall()
 for n,d,count in keys:
  st=start(d);rows=c.execute('select start,o,h,l,c,source_id from index_bars where series=? and session=? and window=1 order by start',(n,d)).fetchall();by={r[0]:r for r in rows};c.execute('insert into coverage values(?,?,?,?,?)',(n,d,count,375,'complete' if count==375 else 'partial'))
  out=[]
  for w in WINDOWS[1:]:
   for t in range(st,st+22500-w*60+1,w*60):
    keys=range(t,t+w*60,60)
    if not all(k in by for k in keys):continue
    chunk=[by[k] for k in keys];line=list(aggregate([r[:5] for r in chunk],w))[0];ids={r[-1] for r in chunk};out.append((n,d,w,*line,next(iter(ids)) if len(ids)==1 else None,'derived_complete'))
  c.executemany('insert into index_bars values(?,?,?,?,?,?,?,?,?,?,?)',out);stats['derived_bars']+=len(out)
 c.commit()
def options(c,src,m,stats):
 for f in sorted(k for k in m if k.endswith('.jsonl.xz')):
  sid=source(c,f,m[f]);batch=[]
  with lzma.open(src/f,'rt') as fh:
   for j,line in enumerate(fh,1):
    a=json.loads(line);stats['rolling_requests']+=1
    if 'err' in a:stats['rolling_errors']+=1;c.execute('insert into issues values(?,?,?)',(sid,str(j),'provider_request_error'));continue
    for side in ('ce','pe'):
     d=a.get(side)
     if not isinstance(d,dict):continue
     ts=d.get('timestamp',[]);ks=('open','high','low','close','strike','volume','oi','iv','spot')
     if any(not isinstance(d.get(k),list) or len(d[k])!=len(ts) for k in ks):c.execute('insert into issues values(?,?,?)',(sid,f'{j}:{side}','array_shape'));stats['rolling_shape_errors']+=1;continue
     for i,t in enumerate(ts):
      if type(t) is not int or t%60:stats['rolling_bad_timestamp']+=1;c.execute('insert into issues values(?,?,?)',(sid,f'{j}:{side}:{i}','timestamp'));continue
      o,h,l,cl,k,v,oi,iv,sp=[num(d[z][i]) for z in ks];day=session(t);status='provisional_rolling' if valid((o,h,l,cl)) and k and k>0 and day==a['d'] and start(day)<=t and t+900<=start(day)+22500 and (t-start(day))%900==0 else 'quarantined_rolling';batch.append((sid,j,i,day,15,t,t+900,None,k,side.upper(),None,o,h,l,cl,v,oi,iv,sp,a.get('code'),a.get('off'),status));stats[status]+=1
     if len(batch)>=10000:c.executemany('insert into option_observations values('+','.join('?'*22)+')',batch);batch.clear()
  c.executemany('insert into option_observations values('+','.join('?'*22)+')',batch);c.commit()
 sid=source(c,RECENT,sha(RECENT));r=sqlite3.connect(RECENT.as_uri()+'?mode=ro',uri=True)
 for j,(day,e,k,side,lot,t,o,h,l,cl) in enumerate(r.execute('select * from options'),1):
  c.execute('insert into option_observations values('+','.join('?'*22)+')',(sid,j,0,day,1,t,t+60,e,k,{'CALL':'CE','PUT':'PE'}[side],lot,o,h,l,cl,None,None,None,None,None,None,'provisional_daymap'));stats['provisional_daymap']+=1
 r.close();c.commit()
def derivatives(c,src,m,stats):
 f=next(k for k in m if k.startswith('nse/'));sid=source(c,f,m[f]);batch=[]
 with lzma.open(src/f,'rt') as fh:
  for j,x in enumerate(csv.DictReader(fh),1):
   o,h,l,cl=[num(x[k]) for k in ('OpnPric','HghPric','LwPric','ClsPric')];status='daily_ohlc_valid' if valid((o,h,l,cl)) else 'daily_ohlc_unusable';batch.append((sid,j,x['TradDt'],x['XpryDt'],num(x['StrkPric']),x['OptnTp'] or None,x['FinInstrmTp'],num(x['NewBrdLotQty']),o,h,l,cl,num(x['TtlTradgVol']),num(x['OpnIntrst']),num(x['ChngInOpnIntrst']),num(x['UndrlygPric']),status));stats[status]+=1
   if len(batch)>=10000:c.executemany('insert into derivatives_daily values('+','.join('?'*17)+')',batch);batch.clear()
 c.executemany('insert into derivatives_daily values('+','.join('?'*17)+')',batch);c.commit()
def main(out):
 t=time.perf_counter();m=verify(SRC);stats=Counter();out=Path(out);assert not out.exists();tmp=out.with_suffix('.building');assert not tmp.exists();c=sqlite3.connect(tmp)
 try:
  c.execute('pragma cache_size=-24000');schema(c);index_archive(c,SRC,m,stats);print('index archives',dict(stats),flush=True);daily_merge(c,stats);resample(c,stats);print('resampling complete',dict(stats),flush=True);options(c,SRC,m,stats);print('options complete',dict(stats),flush=True);derivatives(c,SRC,m,stats)
  c.executescript('create index opt_lookup on option_observations(session,window,strike,side,start);create index daily_lookup on derivatives_daily(session,expiry,strike,side);');meta={'schema':'gdv2-standard-082-v1','point_in_time_verified':False,'execution_authority':False,'mode':'retrospective_research','archive_overlap_policy':'preserve both observations; historical archive preferred pending independent reconciliation','option_identity':'provisional; rolling expiry null; no inferred quote or lot','availability_timestamp':None,'stats':dict(stats)};c.executemany('insert into metadata values(?,?)',[(k,json.dumps(v)) for k,v in meta.items()]);c.commit();assert c.execute('pragma quick_check').fetchone()[0]=='ok';report={'stats':dict(stats),'coverage':c.execute('select series,min(session),max(session),count(*),sum(regular_count),sum(status=\'complete\') from coverage group by series').fetchall(),'tables':{k:c.execute('select count(*) from '+k).fetchone()[0] for k in ('index_bars','index_observations','option_observations','derivatives_daily','issues','source')},'seconds':time.perf_counter()-t,'ai_calls':0};c.close();os.replace(tmp,out);print(json.dumps(report),flush=True)
 except BaseException:c.close();raise
if __name__=='__main__':main(sys.argv[1])
