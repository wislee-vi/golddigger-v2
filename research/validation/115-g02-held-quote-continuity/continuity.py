"""Bounded exact-contract read-only quote collector; receipt evidence, never fill authority."""
import json,hashlib,uuid,time,sqlite3,sys
from pathlib import Path
from datetime import timedelta,time as clock
from adapter import fetch,MASTER,QUOTE,MAX_MASTER,MAX_QUOTE,master_rows,decode_quote,utc,now,session,IST
from evidence import Journal,pack,sha,ID,identity
from receipt_evidence import receipt_check
def rawhash(b):return hashlib.sha256(b).hexdigest()
def regular(t):
 x=utc(t).astimezone(IST);return x.weekday()<5 and clock(9,15)<=x.time()<clock(15,30)
class Collector:
 def __init__(self,path,raw,received,sid,source,generation,connected):
  if source not in ('fixture','provider_transport') or not generation or utc(connected)>utc(received):raise ValueError('source or clock')
  self.j=Journal(path);self.source=source;self.generation=generation;self.connected=connected
  try:
   rows=master_rows(raw,received);self.m=rows[sid];self.sid=sid;self.mh=rawhash(raw)
   self.master={**self.m,'sha256':self.mh};mk='master-blob:'+self.mh
   self.j.append('master_blob',mk,{'raw_hex':raw.hex(),'sha256':self.mh,'authority':False})
   self.anchor=self.j.append('contract_binding','binding:'+sha(pack([self.m,generation,source,connected])),{'master_blob':mk,'record':self.m,'generation':generation,'connected_at':connected,'source':source,'authority':False})
  except BaseException:self.j.close();raise
 def close(self):self.j.close()
 def record(self,raw,requested,received,units,action='sell',failure=None):
  if not utc(self.connected)<=utc(requested)<=utc(received) or utc(self.m['received_at'])>utc(requested):raise ValueError('invalid request clock')
  if type(units) is not int or units<=0 or units%self.m['lot'] or action not in ('buy','sell'):raise ValueError('invalid holding units')
  q=None
  if failure is not None:
   if raw is not None or failure not in ('transport_failure','missing_response'):raise ValueError('invalid failure')
   status=failure
  else:
   try:
    q=decode_quote(raw,self.sid)
    fields={**self.m,**q,'packet_kind':'depth','published_at':None,'master_sha256':self.mh,'connection_generation':self.generation,'depth_received_at':received}
    d={**self.m,'at':received,'connected_at':self.connected,'connection_generation':self.generation,'units':units,'action':action}
    status=receipt_check(self.master,fields,d)
    if utc(received)-utc(requested)>timedelta(seconds=3):status='request_latency_exceeded'
    elif not regular(received):status='outside_regular_session'
   except (ValueError,KeyError,TypeError,IndexError,OverflowError):status='quarantined_invalid_depth'
  body={'binding':self.anchor,'identity':{k:self.m[k] for k in ID},'source':self.source,'generation':self.generation,'requested_at':requested,'received_at':received,'published_at':None,'units':units,'action':action,'raw_hex':raw.hex() if raw is not None else None,'raw_sha256':rawhash(raw) if raw is not None else None,'quote':q,'status':status,'execution_authority':False}
  event='depth:'+sha(pack([self.anchor,requested,received,units,action]));self.j.append('held_depth',event,body);return body
 def probe(self,units):
  t=now()
  try:r,at=fetch(QUOTE,MAX_QUOTE,pack({'NSE_FNO':[int(self.sid)]}).encode())
  except (OSError,ValueError):return self.record(None,t,now(),units,failure='transport_failure')
  return self.record(r,t,at,units)
def coverage(j,contract,start,end,units,expected_source):
 # Existing three-second receipt freshness criterion, not a claim of tick completeness.
 a,b=utc(start),utc(end)
 if b<a or type(units) is not int or units<=0:raise ValueError('interval')
 audit=j.audit();rows=[];breaks=[]
 for raw, in j.c.execute("select body from entries where kind='held_depth' order by seq"):
  r=json.loads(raw)
  if r['identity']!=contract or r['source']!=expected_source:continue
  t=utc(r['received_at'])
  if not a<=t<=b:continue
  if r['raw_hex'] is not None and rawhash(bytes.fromhex(r['raw_hex']))!=r['raw_sha256']:raise ValueError('raw drift')
  rows.append((t,r))
 prev=a;gen=None
 for t,r in rows:
  if t<prev:breaks.append('out_of_order')
  if t-prev>timedelta(seconds=3):breaks.append('receipt_gap')
  if gen is not None and gen!=r['generation']:breaks.append('connection_changed')
  if r['status']!='receipt_only_research' or r['units']<units:breaks.append('invalid_or_insufficient_depth')
  if r['action']!='sell':breaks.append('wrong_side')
  prev=t;gen=r['generation']
 if not rows:breaks.append('no_quotes')
 if b-prev>timedelta(seconds=3):breaks.append('trailing_gap')
 return {'observations':len(rows),'receipt_path_complete':not breaks,'gaps':breaks,'source_time_verified':False,'independently_authenticated':False,'execution_authority':False,'audit':audit}
def main(path):
 start=now();raw,at=fetch(MASTER,MAX_MASTER);rows=master_rows(raw,at)
 if not rows:raise ValueError('no contracts')
 # Identity probe only, not a position selection recommendation.
 sid=min(rows,key=lambda k:(rows[k]['expiry'],abs(rows[k]['strike']-25000),rows[k]['side'],int(k)))
 c=Collector(path,raw,at,sid,'provider_transport',uuid.uuid4().hex,start)
 try:
  samples=[]
  for i in range(3):
   samples.append(c.probe(c.m['lot']))
   if i<2:time.sleep(1)
  a=coverage(c.j,{k:c.m[k] for k in ID},samples[0]['received_at'],samples[-1]['received_at'],c.m['lot'],'provider_transport')
  return {'contract':c.m,'master_sha256':c.mh,'contracts':len(rows),'statuses':[r['status'] for r in samples],'coverage':a,'execution_authority':False,'production_certified':False}
 finally:c.close()
if __name__=='__main__':print(pack(main(Path(sys.argv[1]))))
