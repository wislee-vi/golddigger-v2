"""Read-only Dhan evidence adapter. No order endpoint or execution authority."""
import csv,io,json,hashlib,math,re,urllib.request,urllib.error
from datetime import datetime,date,timezone,timedelta,time
from decimal import Decimal
from pathlib import Path
from evidence import Journal,identity,pack,sha
IST=timezone(timedelta(hours=5,minutes=30))
MASTER='https://images.dhan.co/api-data/api-scrip-master-detailed.csv'
QUOTE='http://127.0.0.1:8765/v2/marketfeed/quote'
FIELDS=('EXCH_ID','SEGMENT','SECURITY_ID','INSTRUMENT','UNDERLYING_SYMBOL','LOT_SIZE','SM_EXPIRY_DATE','STRIKE_PRICE','OPTION_TYPE')
MAX_MASTER=96*1024*1024; MAX_QUOTE=1024*1024
def now():return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def utc(s):
 if not isinstance(s,str) or not s.endswith('Z'):raise ValueError('UTC required')
 return datetime.fromisoformat(s[:-1]+'+00:00')
def session(s):return utc(s).astimezone(IST).date().isoformat()
def integer(v):
 n=Decimal(v)
 if not n.is_finite() or n!=n.to_integral_value() or not 0<n<=10**10:raise ValueError('invalid integral field')
 return int(n)
def master_rows(raw,received):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_MASTER:raise ValueError('master size')
 rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
 if not rd.fieldnames or len(rd.fieldnames)!=len(set(rd.fieldnames)) or not set(FIELDS)<=set(rd.fieldnames):raise ValueError('master schema')
 out={};ids=set();ambiguous=set();day=session(received)
 for r in rd:
  if r['EXCH_ID']!='NSE' or r['SEGMENT']!='D' or r['INSTRUMENT']!='OPTIDX' or r['UNDERLYING_SYMBOL']!='NIFTY':continue
  sid=str(integer(r['SECURITY_ID']))
  if sid in ids:ambiguous.add(sid)
  ids.add(sid)
  expiry=date.fromisoformat(r['SM_EXPIRY_DATE']).isoformat()
  if expiry<day:continue
  m={'provider':'Dhan','segment':'NSE_FNO','security_id':sid,'expiry':expiry,'strike':integer(r['STRIKE_PRICE']),'side':r['OPTION_TYPE'],'lot':integer(r['LOT_SIZE']),'session':day,'received_at':received}
  identity(m);out[sid]=m
 for k in ambiguous:out.pop(k,None)
 # Duplicate economic identity is ambiguous even with distinct numeric IDs.
 counts={}
 for m in out.values():
  k=(m['expiry'],m['strike'],m['side']);counts[k]=counts.get(k,0)+1
 return {sid:m for sid,m in out.items() if counts[(m['expiry'],m['strike'],m['side'])]==1}
def unique(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('duplicate JSON key')
  d[k]=v
 return d
def decode_quote(raw,sid):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_QUOTE:raise ValueError('quote size')
 a=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
 if a.get('status')!='success':raise ValueError('provider failure')
 seg=a['data']['NSE_FNO']
 if set(seg)!={sid}:raise ValueError('response identity mismatch')
 q=seg[sid];d=q['depth'];b=d['buy'][0];s=d['sell'][0]
 bp,ap=b['price'],s['price'];bq,aq=b['quantity'],s['quantity']
 if any(type(v) not in (int,float) or not math.isfinite(v) for v in (bp,ap)) or not 0<bp<=ap:raise ValueError('invalid depth prices')
 if any(type(v) is not int or v<=0 for v in (bq,aq)):raise ValueError('invalid depth quantity')
 return {'bid':bp,'ask':ap,'bid_size':bq,'ask_size':aq,'last_trade_time':q.get('last_trade_time')}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):raise ValueError('redirect refused')
def fetch(url,limit,payload=None):
 if url not in (MASTER,QUOTE):raise ValueError('endpoint not allowed')
 req=urllib.request.Request(url,data=payload,headers={'Accept-Encoding':'identity',**({'Content-Type':'application/json'} if payload else {})})
 op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
 with op.open(req,timeout=20) as r:
  if r.status!=200:raise ValueError('HTTP failure')
  raw=r.read(limit+1)
  if not 0<len(raw)<=limit:raise ValueError('response size')
  return raw,now()
def ingest(j,raw_master,master_at,raw_quote,quote_at,sid,started,source):
 if source not in ('fixture','provider_transport'):raise ValueError('source')
 if not utc(started)<=utc(master_at)<=utc(quote_at):raise ValueError('receipt chronology')
 rows=master_rows(raw_master,master_at)
 if sid not in rows:raise ValueError('missing or ambiguous security ID')
 m=rows[sid];mh=hashlib.sha256(raw_master).hexdigest()
 # Retain master bytes once per dated receipt; derived mapping is bound to exact bytes.
 mk='raw-master:'+sha(pack([mh,master_at,source]))
 j.append('raw_master',mk,{'raw_hex':raw_master.hex(),'sha256':mh,'received_at':master_at,'source':source,'authority':False})
 me=j.append('parsed_master','parsed:'+sha(pack([mk,m])),{'master_key':mk,'record':m,'source_hash':mh,'source':source,'identity_status':'parsed_from_raw_not_independently_attested','authority':False})
 qh=hashlib.sha256(raw_quote).hexdigest();qk='raw-quote:'+sha(pack([sid,qh,quote_at,source]))
 j.append('raw_quote',qk,{'raw_hex':raw_quote.hex(),'sha256':qh,'security_id':sid,'received_at':quote_at,'master_event':me,'source':source,'authority':False})
 try:
  q=decode_quote(raw_quote,sid)
  local=utc(quote_at).astimezone(IST)
  if session(master_at)!=session(quote_at):status='session_mismatch'
  elif local.weekday()>=5 or not time(9,15)<=local.time()<time(15,30):status='outside_regular_session'
  else:status='receipt_only_research' # exchange holiday/source-time review still required
 except (KeyError,ValueError,TypeError,IndexError,OverflowError):
  q=None;status='quarantined_invalid_depth'
 result={'master_event':me,'raw_quote_key':qk,'record':m,'quote':q,'status':status,'source':source,'published_at':None,'received_at':quote_at,'execution_authority':False,'production_certified':False}
 j.append('provider_observation','observation:'+sha(pack([qk,me])),result)
 return result
def capture(path):
 start=now();raw,mt=fetch(MASTER,MAX_MASTER);rows=master_rows(raw,mt)
 if not rows:raise ValueError('no unambiguous current NIFTY contracts in provider master')
 # Deterministic identity probe only; not a recommendation or a trading candidate.
 sid=min(rows,key=lambda k:(rows[k]['expiry'],rows[k]['strike'],rows[k]['side'],int(k)))
 request=pack({'NSE_FNO':[int(sid)]}).encode()
 j=Journal(path)
 try:
  # Preserve fetched master even when the quote endpoint fails.
  mh=hashlib.sha256(raw).hexdigest();mk='raw-master:'+sha(pack([mh,mt,'provider_transport']))
  j.append('raw_master',mk,{'raw_hex':raw.hex(),'sha256':mh,'received_at':mt,'source':'provider_transport','authority':False})
  try:qr,qt=fetch(QUOTE,MAX_QUOTE,request)
  except (OSError,ValueError,urllib.error.URLError) as e:
   return {'status':'quote_transport_failed','error_type':type(e).__name__,'master_sha256':mh,'contracts':len(rows),'audit':j.audit(),'execution_authority':False}
  result=ingest(j,raw,mt,qr,qt,sid,start,'provider_transport')
  return {'result':result,'contracts':len(rows),'master_sha256':mh,'audit':j.audit(),'execution_authority':False}
 finally:j.close()
if __name__=='__main__':
 import sys
 print(pack(capture(Path(sys.argv[1]))))
