import hashlib,json,os,sys,tempfile
from collections import defaultdict
from datetime import date,datetime,time,timedelta
from pathlib import Path
from refresh import IST,SERIES,request,normalize
ROOT=Path('/var/lib/gdv2-index-replay-cycle')
DESK=Path('/var/lib/gdv2-canonical-index')
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,h):
 r=p.read_bytes()
 if sha(r)!=h:raise ValueError('hash mismatch')
 return json.loads(r)
def atomic(path,obj,immutable=False):
 b=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 if immutable and path.exists():
  if path.read_bytes()!=b:raise ValueError('immutable session conflict')
  return sha(b)
 fd,tmp=tempfile.mkstemp(prefix='.new-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
  os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
 return sha(b)
def partition(rows):
 out=defaultdict(list)
 for r in rows:
  if len(r)!=5 or type(r[0]) is not int:raise ValueError('row schema')
  dt=datetime.fromtimestamp(r[0],IST);out[str(dt.date())].append(r)
 return out
def expected(d):
 t=int(datetime.combine(date.fromisoformat(d),time(9,15),IST).timestamp())
 return list(range(t,t+375*60,60))
def certified_shape(d,rows):
 return [r[0] for r in rows]==expected(d)
def reconcile(d,nifty):
 try:
  man=json.loads((DESK/'manifest.json').read_bytes())
  meta=man['sessions'][d]
  if meta['status']!='finalized':return {'status':'desk_not_finalized'}
  if meta['path']!=f'sessions/{d}.json':raise ValueError('unexpected path')
  rows=read(DESK/meta['path'],meta['archive_sha256'])['rows']
  if not certified_shape(d,rows):raise ValueError('desk coverage')
  delta=sum(any(abs(a-b)>1e-7 for a,b in zip(x,y,strict=True)) for x,y in zip(rows,nifty,strict=True))
  return {'status':'exact_match' if delta==0 else 'different_source_values','compared_rows':len(rows),'ohlc_differences':delta,'desk_sha256':meta['archive_sha256'],'preferred_replay_source':'dhan_chart'}
 except (KeyError,ValueError,OSError):return {'status':'desk_comparison_unavailable'}
def publish(rows_by_name, existing, provenance):
 days=sorted(set().union(*(set(x) for x in rows_by_name.values())))
 withheld={}
 for d in days:
  group={n:rows_by_name[n].get(d,[]) for n in SERIES}
  if d in existing:
   # Re-fetches cannot change a prior publication. Surface mismatches without overwriting it.
   mismatch=[]
   for n,rows in group.items():
    meta=existing[d]['series'][n]
    p=ROOT/meta['path']
    if read(p,meta['sha256'])['rows']!=rows:mismatch.append(n)
   if mismatch:withheld[d]={'reason':'revision_or_partial_no_overwrite','series':mismatch}
   continue
  if not all(certified_shape(d,rows) for rows in group.values()):
   withheld[d]={'reason':'not_full_paired_regular_session','rows':{n:len(rows) for n,rows in group.items()}}
   continue
  day=ROOT/'sessions'/d;day.mkdir(exist_ok=True)
  mapped={}
  for n,rows in group.items():
   f=day/(n+'.json')
   h=atomic(f,{'series':n,'timestamp_convention':'bar start epoch seconds','session':d,'source':'Dhan one-minute historical chart','rows':rows},immutable=True)
   mapped[n]={'path':str(f.relative_to(ROOT)),'sha256':h,'rows':len(rows)}
  existing[d]={'series':mapped,'desk_reconciliation':reconcile(d,group['nifty']),'capture':provenance}
 return withheld
def manifest(sessions,withheld):
 return {'schema':1,'mode':'canonical_index_candle_replay','source':'Dhan historical chart; regular paired sessions only',
  'as_of':datetime.now(IST).isoformat(),'first_finalized':min(sessions,default=None),'last_finalized':max(sessions,default=None),
  'count':len(sessions),'sessions':sessions,'withheld':withheld,'option_quotes':False}
def seed(base):
 evidence=json.loads((base/'refresh-manifest.json').read_bytes())
 rows={n:partition(read(base/(n+'.json'),evidence['records'][n]['snapshot_sha256'])['rows']) for n in SERIES}
 result={}; withheld=publish(rows,result,{'window':str(evidence['from'])+' to '+str(evidence['through']),'source_manifest_sha256':sha((base/'refresh-manifest.json').read_bytes())})
 assert max(result)==evidence['through']
 atomic(ROOT/'manifest.json',manifest(result,withheld))
 atomic(ROOT/'status.json',{'status':'seeded','last_finalized':max(result),'sessions':len(result),'withheld':withheld,'as_of':datetime.now(IST).isoformat()})
 print('Seeded paired sessions:',len(result),min(result),max(result),'withheld',withheld)
def cycle(now):
 today=now.date()
 if now.time()<time(15,39) and now.weekday()<5:
  return
 bind=ROOT/'manifest.json'
 m=json.loads(bind.read_bytes()); existing=m['sessions']
 lo=max(date.fromisoformat(m['first_finalized']),date.fromisoformat(m['last_finalized'])-timedelta(days=3))
 hi=today
 if hi<lo:return
 if (hi-lo).days>35:hi=lo+timedelta(days=35)
 raw_dir=ROOT/'receipts'; raw_dir.mkdir(exist_ok=True)
 hashes={}; rows={}
 try:
  for n in SERIES:
   raw=request(n,lo,hi)
   h=sha(raw); p=raw_dir/(h+'.json')
   if not p.exists():p.write_bytes(raw)
   hashes[n]=h; rows[n]=partition(normalize(raw,lo,hi).values())
 except Exception as e:
  atomic(ROOT/'status.json',{'status':'source_error','last_finalized':m['last_finalized'],'as_of':now.isoformat(),'kind':type(e).__name__});return
 withheld=publish(rows,existing,{'raw_sha256':hashes,'from':str(lo),'through':str(hi)})
 old=m['withheld'];old.update(withheld)
 for d in list(old):
  if d in existing and old[d].get('reason')!='revision_or_partial_no_overwrite':old.pop(d)
 atomic(bind,manifest(existing,old))
 atomic(ROOT/'status.json',{'status':'checked','last_finalized':max(existing),'target':str(today),'target_finalized':str(today) in existing,
  'as_of':now.isoformat(),'sessions':len(existing),'exception':withheld.get(str(today))})
if __name__=='__main__':
 if len(sys.argv)>1:seed(Path(sys.argv[1]))
 else:cycle(datetime.now(IST))
