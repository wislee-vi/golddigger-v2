"""Closed synthetic lifecycle journal. No broker, live or paper order authority."""
import sqlite3,hashlib,json,sys
from fractions import Fraction as F
from synthetic_lifecycle import setup,bars,S,T,M
from core.contracts import Status
from execution import replay

def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(pack(x).encode()).hexdigest()
def fixture():
 b,p,v=setup();d,_,_=b.decide(p,v,S)
 if not d.approved:raise ValueError('risk veto')
 r=replay(p,d,bars(),slip_bps=50,round_trip_fee=100)
 if not r.valid or len(r.events)!=2:raise ValueError('unresolved replay')
 entry,exit=r.events;s=b.fill(entry)
 if s.status is not Status.OPEN:raise ValueError('entry veto')
 b.observe(s.position,T+2*M,'c'*64,110,True);s,net,_=b.fill(exit)
 if s.status is not Status.CLOSED or b.position is not None or net!=F(r.net):raise ValueError('reconciliation')
 return {'proposal':p.to_dict(),'risk':d.to_dict(),'entry':entry.to_dict(),'exit':exit.to_dict(),'gross':str(F(r.gross)),'fees':str(F(r.fees)),'net':str(net),'starting_equity':'100000','closing_equity':str(b.closed.equity),'mode':'synthetic_fixture','authority':False}
class Ledger:
 def __init__(self,path):
  self.c=sqlite3.connect(path);self.c.execute('pragma synchronous=FULL');self.c.executescript('''create table if not exists trades(book text not null,trade_id text not null,payload text not null,sha text not null,primary key(book,trade_id));create trigger if not exists no_edit before update on trades begin select raise(abort,'append only');end;create trigger if not exists no_delete before delete on trades begin select raise(abort,'append only');end;''');self.c.commit()
 def close(self):self.c.close()
 def execute_fixture(self,book):
  if not isinstance(book,str) or not book.startswith('synthetic-') or len(book)>80:raise ValueError('research book required')
  x=fixture();key=x['proposal']['opportunity_id'];raw=pack(x);h=digest(x);c=self.c;c.execute('begin immediate')
  try:
   old=c.execute('select payload,sha from trades where book=? and trade_id=?',(book,key)).fetchone()
   if old and old!=(raw,h):raise ValueError('conflicting replay')
   if not old:c.execute('insert into trades values(?,?,?,?)',(book,key,raw,h))
   c.commit();return self.reconcile(book)
  except BaseException:c.rollback();raise
 def reconcile(self,book):
  rows=self.c.execute('select trade_id,payload,sha from trades where book=?',(book,)).fetchall();gross=fees=net=F(0)
  for key,raw,h in rows:
   x=json.loads(raw)
   if digest(x)!=h or x['proposal']['opportunity_id']!=key or x['authority'] is not False:raise ValueError('ledger integrity')
   if F(x['gross'])-F(x['fees'])!=F(x['net']) or F(x['starting_equity'])+F(x['net'])!=F(x['closing_equity']):raise ValueError('ledger arithmetic')
   gross+=F(x['gross']);fees+=F(x['fees']);net+=F(x['net'])
  return {'book':book,'trades':len(rows),'gross':str(gross),'fees':str(fees),'net':str(net),'closing_equity':str(F(100000)+net),'open_positions':0,'authority':False,'release_certified':False}
if __name__=='__main__':
 l=Ledger(sys.argv[1]);print(pack(l.execute_fixture('synthetic-090')));l.close()
