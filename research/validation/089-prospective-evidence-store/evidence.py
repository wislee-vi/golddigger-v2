"""Research-only append journal. Consistency is not source authentication."""
import sqlite3,json,hashlib,re
from datetime import datetime,timedelta,timezone,date
from forward_gate import check
from receipt_evidence import receipt_check
ID=('provider','segment','security_id','expiry','strike','side','lot')
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def z(s):
 if not isinstance(s,str) or not s.endswith('Z'):raise ValueError('UTC timestamp required')
 return datetime.fromisoformat(s[:-1]+'+00:00')
def identity(m):
 if m['provider']!='Dhan' or m['segment']!='NSE_FNO' or not re.fullmatch('[1-9][0-9]*',m['security_id']) or m['side'] not in ('CE','PE') or any(type(m[k]) is not int or m[k]<=0 for k in ('strike','lot')):raise ValueError('contract identity')
 if date.fromisoformat(m['expiry'])<date.fromisoformat(m['session']):raise ValueError('expired contract')
 if z(m['received_at']).astimezone(timezone(timedelta(hours=5,minutes=30))).date().isoformat()!=m['session']:raise ValueError('master session')
 return tuple(m[k] for k in ID)
class Journal:
 def __init__(self,path):
  self.c=sqlite3.connect(path);self.c.execute('pragma synchronous=FULL');self.c.executescript('''create table if not exists entries(seq integer primary key,kind text not null,event_id text unique not null,body text not null,prev text not null,digest text not null);create trigger if not exists no_edit before update on entries begin select raise(abort,'append only');end;create trigger if not exists no_delete before delete on entries begin select raise(abort,'append only');end;''');self.c.commit()
 def close(self):self.c.close()
 def append(self,kind,key,body):
  raw=pack(body);c=self.c;c.execute('begin immediate')
  try:
   old=c.execute('select kind,body,digest from entries where event_id=?',(key,)).fetchone()
   if old:
    if old[:2]!=(kind,raw):raise ValueError('conflicting event ID')
    c.commit();return old[2]
   last=c.execute('select digest from entries order by seq desc limit 1').fetchone();prev=last[0] if last else '0'*64;h=sha(pack([kind,key,raw,prev]));c.execute('insert into entries(kind,event_id,body,prev,digest) values(?,?,?,?,?)',(kind,key,raw,prev,h));c.commit();return h
  except BaseException:c.rollback();raise
 def master(self,m,raw_master):
  identity(m);h=hashlib.sha256(raw_master).hexdigest()
  # Exact source bytes retained; caller-supplied parsed identity is NOT authenticated by this journal.
  body={'record':m,'raw_hex':raw_master.hex(),'source_hash':h,'identity_authentication':'unverified','authority':False};return self.append('master',h+':'+sha(pack(m)),body)
 def quote(self,key,master_event,q,raw,decision):
  row=self.c.execute("select body from entries where kind='master' and digest=?",(master_event,)).fetchone()
  if not row:raise ValueError('unregistered master')
  m=json.loads(row[0]);record=m['record'];identity(record);h=m['source_hash'];master={**record,'sha256':h,'pinned_sha256':h};assert hashlib.sha256(bytes.fromhex(m['raw_hex'])).hexdigest()==h
  if any(q.get(k)!=master[k] for k in ID):status='identity_mismatch'
  elif q.get('published_at') is None:status=receipt_check(master,q,decision)
  else:status=check(master,q,decision['at'])
  return self.append('quote',key,{'master_event':master_event,'quote':q,'raw_hex':raw.hex(),'raw_sha256':hashlib.sha256(raw).hexdigest(),'decision':decision,'consistency':status,'identity_authentication':'unverified','execution_authority':False,'holdout':'prospective_unreviewed'})
 def audit(self):
  prev='0'*64;count=0
  for kind,key,raw,p,h in self.c.execute('select kind,event_id,body,prev,digest from entries order by seq'):
   if p!=prev or h!=sha(pack([kind,key,raw,p])):raise ValueError('chain mismatch')
   prev=h;count+=1
  return {'events':count,'head':prev,'execution_authority':False}
