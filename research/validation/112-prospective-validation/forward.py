"""Prospective research evidence intake. No paper orders, fills or certification authority."""
import sqlite3,json,hashlib,re
from datetime import datetime,date,time,timezone,timedelta
from pathlib import Path
IST=timezone(timedelta(hours=5,minutes=30))
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(pack(x).encode()).hexdigest()
def filehash(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def utc(s):
 if not isinstance(s,str) or not s.endswith('Z'):raise ValueError('UTC required')
 return datetime.fromisoformat(s[:-1]+'+00:00')
def day(s):return utc(s).astimezone(IST).date().isoformat()
def hexhash(s):return isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s) is not None
def protocol(p):
 if set(p)!={'frozen_at','first_session','build_sha256','requirements','authority'}:raise ValueError('protocol schema')
 if date.fromisoformat(p['first_session'])<=date.fromisoformat(day(p['frozen_at'])) or not hexhash(p['build_sha256']) or p['authority'] is not False:raise ValueError('freeze boundary')
 if p['requirements']!={'sessions':30,'trades':50,'flag_sessions':30}:raise ValueError('release requirements')
 return digest(p)
def classify(p,r):
 required={'session','received_at','source','source_sha256','build_sha256','status'}
 if set(r)!=required:raise ValueError('observation schema')
 d=date.fromisoformat(r['session']);local=utc(r['received_at']).astimezone(IST)
 if day(r['received_at'])!=r['session'] or not hexhash(r['source_sha256']):raise ValueError('observation lineage')
 if r['build_sha256']!=p['build_sha256']:return 'build_mismatch'
 if r['source']=='fixture':return 'synthetic_excluded'
 if r['source']!='provider_transport':return 'source_unverified'
 if utc(r['received_at'])<=utc(p['frozen_at']) or r['session']<p['first_session']:return 'pre_freeze_excluded'
 if d.weekday()>=5 or not time(9,15)<=local.time()<time(15,30):return 'outside_regular_session'
 if r['status']!='receipt_only_research':return 'invalid_or_missing_depth'
 return 'receipt_only_unreviewed'
class Store:
 def __init__(self,path,p):
  self.p=p;self.pin=protocol(p);self.c=sqlite3.connect(path,timeout=5);self.c.execute('pragma synchronous=FULL');self.c.executescript("""create table if not exists protocol(pin text primary key,body text not null);create table if not exists observations(seq integer primary key,event text unique not null,body text not null,prev text not null,sha text not null);create trigger if not exists no_pu before update on protocol begin select raise(abort,'immutable');end;create trigger if not exists no_pd before delete on protocol begin select raise(abort,'immutable');end;create trigger if not exists no_ou before update on observations begin select raise(abort,'immutable');end;create trigger if not exists no_od before delete on observations begin select raise(abort,'immutable');end;""")
  self.c.execute('begin immediate')
  try:
   rows=self.c.execute('select pin,body from protocol').fetchall()
   if rows and rows!=[(self.pin,pack(p))]:raise ValueError('frozen protocol mismatch')
   if not rows:self.c.execute('insert into protocol values(?,?)',(self.pin,pack(p)))
   self.c.commit()
  except BaseException:self.c.rollback();self.c.close();raise
 def close(self):self.c.close()
 def audit(self):
  if self.c.execute('select pin,body from protocol').fetchall()!=[(self.pin,pack(self.p))]:raise ValueError('protocol integrity')
  prev='0'*64;counts={};days=set();n=0
  for event,raw,p,h in self.c.execute('select event,body,prev,sha from observations order by seq'):
   b=json.loads(raw)
   if p!=prev or h!=digest([self.pin,event,raw,p]) or event!=digest(b['record']) or b['classification']!=classify(self.p,b['record']):raise ValueError('journal integrity')
   status=b['classification'];counts[status]=counts.get(status,0)+1
   if status=='receipt_only_unreviewed':days.add(b['record']['session'])
   prev=h;n+=1
  return {'protocol_sha256':self.pin,'observations':n,'classifications':counts,'unreviewed_receipt_sessions':len(days),'accepted_forward_sessions':0,'accepted_forward_trades':0,'accepted_forward_flag_sessions':0,'required_sessions':30,'required_trades':50,'required_flag_sessions':30,'head':prev,'independent_review':False,'execution_authority':False,'production_certified':False}
 def append(self,r):
  b={'record':r,'classification':classify(self.p,r)};event=digest(r);raw=pack(b)
  self.c.execute('begin immediate')
  try:
   a=self.audit();old=self.c.execute('select body from observations where event=?',(event,)).fetchone()
   if old and old!=(raw,):raise ValueError('conflicting event')
   if not old:self.c.execute('insert into observations(event,body,prev,sha) values(?,?,?,?)',(event,raw,a['head'],digest([self.pin,event,raw,a['head']])))
   out=self.audit();self.c.commit();return out
  except BaseException:self.c.rollback();raise
def import_probe(s,report):
 # Existing genuine capture, deliberately not a prospective holdout session.
 a=json.loads(report.read_text());q=a['result']
 if a['execution_authority'] is not False or q['execution_authority'] is not False or q['source']!='provider_transport':raise ValueError('invalid reference')
 return s.append({'session':q['record']['session'],'received_at':q['received_at'],'source':q['source'],'source_sha256':filehash(report),'build_sha256':s.p['build_sha256'],'status':q['status']})
if __name__=='__main__':
 import sys
 p=json.loads(Path(__file__).with_name('protocol.json').read_text());s=Store(Path(sys.argv[1]),p)
 try:print(pack(import_probe(s,Path('/var/lib/gdv2-test/107-provider/report.json'))))
 finally:s.close()
