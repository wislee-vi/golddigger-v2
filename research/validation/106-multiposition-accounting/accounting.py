"""Synthetic accounting only. Integer paise, explicit fees; no trade admission or execution."""
import sqlite3,json,hashlib,re
from dataclasses import dataclass,asdict
from fractions import Fraction

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def integer(x,minimum=0):
 if type(x) is not int or not minimum<=x<=10**12:raise ValueError('invalid integer')
 return x
def key(x):
 if not isinstance(x,str) or not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}',x):raise ValueError('invalid key')
 return x
@dataclass(frozen=True)
class Fill:
 event:str;contract:str;side:str;qty:int;lot:int;price:int;fee:int;at:int
 def check(self):
  key(self.event);key(self.contract);integer(self.qty,1);integer(self.lot,1);integer(self.price,1);integer(self.fee);integer(self.at,1)
  if self.qty%self.lot or self.side not in ('BUY','SELL'):raise ValueError('invalid fill')
class Book:
 def __init__(self,path,book,initial):
  key(book);integer(initial,1)
  if not book.startswith('synthetic-'):raise ValueError('synthetic book only')
  self.book=book;self.initial=initial;self.c=sqlite3.connect(path,timeout=5);self.c.execute('pragma synchronous=FULL');self.c.executescript('''create table if not exists books(name text primary key,initial integer not null);create table if not exists fills(seq integer primary key,book text not null,event text not null,body text not null,prev text not null,hash text not null,unique(book,event));create trigger if not exists no_edit before update on fills begin select raise(abort,'immutable');end;create trigger if not exists no_delete before delete on fills begin select raise(abort,'immutable');end;create trigger if not exists no_book_edit before update on books begin select raise(abort,'immutable');end;create trigger if not exists no_book_delete before delete on books begin select raise(abort,'immutable');end;''');self.c.execute('insert or ignore into books values(?,?)',(book,initial));self.c.commit()
  if self.c.execute('select initial from books where name=?',(book,)).fetchone()!=(initial,):raise ValueError('initial mismatch')
 def close(self):self.c.close()
 def _replay(self):
  cash=self.initial;positions={};gross=Fraction(0);fees=0;prev='0'*64;last=0;n=0
  for event,raw,p,h in self.c.execute('select event,body,prev,hash from fills where book=? order by seq',(self.book,)):
   if p!=prev or digest(canonical([self.book,event,raw,p]))!=h:raise ValueError('chain corruption')
   f=Fill(**json.loads(raw));f.check()
   if f.event!=event or f.at<last:raise ValueError('event chronology')
   q,cost,lot=positions.get(f.contract,(0,Fraction(0),f.lot))
   if lot!=f.lot:raise ValueError('lot changed')
   if f.side=='BUY':
    cash-=f.qty*f.price+f.fee;q+=f.qty;cost+=f.qty*f.price
    if cash<0:raise ValueError('cash deficit')
   else:
    if f.qty>q:raise ValueError('oversell')
    basis=cost*f.qty/q;gross+=f.qty*f.price-basis;cost-=basis;q-=f.qty;cash+=f.qty*f.price-f.fee
    if cash<0:raise ValueError('cash deficit')
   positions[f.contract]=(q,cost,lot);fees+=f.fee;prev=h;last=f.at;n+=1
  basis=sum((c for q,c,l in positions.values()),Fraction(0))
  if cash+basis!=self.initial+gross-fees:raise ValueError('accounting invariant')
  return {'book':self.book,'events':n,'cash_paise':cash,'open_cost_paise':str(basis),'realized_gross_paise':str(gross),'fees_paid_paise':fees,'realized_gross_less_all_paid_fees_paise':str(gross-fees),'positions':{k:{'qty':q,'cost_paise':str(c),'lot':l} for k,(q,c,l) in positions.items() if q},'head':prev,'last':last,'authority':False,'production_certified':False}
 def reconcile(self):return self._replay()
 def append(self,f):
  f.check();raw=canonical(asdict(f));self.c.execute('begin immediate')
  try:
   state=self._replay();old=self.c.execute('select body from fills where book=? and event=?',(self.book,f.event)).fetchone()
   if old:
    if old!=(raw,):raise ValueError('conflicting duplicate')
   else:
    if f.at<state['last']:raise ValueError('out of order')
    p=state['head'];self.c.execute('insert into fills(book,event,body,prev,hash) values(?,?,?,?,?)',(self.book,f.event,raw,p,digest(canonical([self.book,f.event,raw,p]))))
   result=self._replay();self.c.commit();return result
  except BaseException:self.c.rollback();raise
