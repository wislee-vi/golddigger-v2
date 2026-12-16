import collections,hashlib,json,math,os,time
from datetime import date,datetime,time as tt,timedelta
from pathlib import Path
from urllib.request import Request,HTTPRedirectHandler,ProxyHandler,build_opener
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')
P=Path('/srv/gdv2-research/inputs/observed-index')
URL='http://127.0.0.1:8765/v2/charts/intraday'
SERIES={'nifty':'13','vix':'21'}
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
def request(name,a,b):
 payload={'securityId':SERIES[name],'exchangeSegment':'IDX_I','instrument':'INDEX','interval':'1','fromDate':a.isoformat()+' 00:00:00','toDate':(b+timedelta(days=1)).isoformat()+' 00:00:00'}
 req=Request(URL,json.dumps(payload).encode(),{'Content-Type':'application/json'},method='POST')
 with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=17) as r:
  raw=r.read(4_000_001)
 if len(raw)>4_000_000:raise ValueError('raw bound')
 return raw
def normalize(raw,a,b):
 x=json.loads(raw); cols=[x[k] for k in ('timestamp','open','high','low','close')]
 if len({len(y) for y in cols})!=1:raise ValueError('column lengths')
 out={}; prev=-1
 for t,o,h,l,c in zip(*cols,strict=True):
  if type(t) not in (int,float) or not math.isfinite(t) or t!=int(t) or t%60:raise ValueError('epoch')
  t=int(t)
  if t<=prev:raise ValueError('duplicate or unordered')
  prev=t
  z=datetime.fromtimestamp(t,IST)
  if not a<=z.date()<=b or not tt(9,15)<=z.time()<tt(15,30):continue
  if not all(type(v) in (int,float) and math.isfinite(v) for v in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:raise ValueError('OHLC')
  out[t]=[t,o,h,l,c]
 return out
def counts(rows):
 c=collections.Counter()
 for t in rows:c[str(datetime.fromtimestamp(t,IST).date())]+=1
 return c
def digest(b):return hashlib.sha256(b).hexdigest()
def dump(p,x):
 data=(json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
 p.write_bytes(data);return digest(data)
def refresh(out,a,b):
 out.mkdir(exist_ok=False)
 report={'from':str(a),'through':str(b),'records':{},'source':'Dhan read-only one-minute index charts','as_of':datetime.now(IST).isoformat()}
 days=[]
 d=a
 while d<=b:
  last=min(b,d+timedelta(days=35));days.append((d,last));d=last+timedelta(days=1)
 for name in SERIES:
  raw_sources=[]; fresh={}
  for lo,hi in days:
   raw=request(name,lo,hi); key=f'{name}-{lo}-{hi}.raw.json';(out/key).write_bytes(raw)
   part=normalize(raw,lo,hi)
   if set(part)&set(fresh):raise ValueError('range collision')
   fresh.update(part)
   raw_sources.append({'from':str(lo),'through':str(hi),'rows':len(part),'sha256':digest(raw),'path':key})
   time.sleep(.5)
  if not fresh:raise ValueError('no rows for '+name)
  old={r[0]:r for r in json.loads((P/(name+'.json')).read_bytes())['rows']}
  overlap=set(old)&set(fresh)
  diffs=[t for t in overlap if any(abs(v-w)>1e-7 for v,w in zip(old[t],fresh[t],strict=True))]
  daily=counts(fresh)
  meta={'series':name,'timestamp_convention':'bar start epoch seconds','source':'Dhan chart download','venue':'NSE','rows':list(fresh.values())}
  h=dump(out/(name+'.json'),meta)
  report['records'][name]={'rows':len(fresh),'sessions':len(daily),'complete_sessions':sum(n==375 for n in daily.values()),'partial_sessions':{d:n for d,n in daily.items() if n!=375},'first_day':min(daily),'last_day':max(daily),'overlap_rows':len(overlap),'overlap_ohlc_revisions':len(diffs),'old_rows_missing_in_requested_range':sum(t not in fresh and a<=datetime.fromtimestamp(t,IST).date()<=b for t in old),'source_slices':raw_sources,'snapshot_sha256':h}
 dump(out/'refresh-manifest.json',report)
 print(json.dumps({k:{x:y for x,y in v.items() if x!='source_slices'} for k,v in report['records'].items()},indent=2))
if __name__=='__main__':
 import sys
 refresh(Path(sys.argv[1]),date.fromisoformat(sys.argv[2]),date.fromisoformat(sys.argv[3]))
