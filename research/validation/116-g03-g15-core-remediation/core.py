"""Research-only corrections: exact fee schedules, conservative pooled premium
exposure, session-block statistics, immutable evidence checks and backup drills.
No live execution or independent approval."""
import hashlib,json,math,sqlite3,statistics,random
from pathlib import Path
from fractions import Fraction
from datetime import date
from accounting import Book,Fill

def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def hashfile(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def positive(x,zero=False):
 if type(x) is not int or x<(0 if zero else 1):raise ValueError('integer paise or units required')
 return x
def ratio(x):
 if not isinstance(x,str):raise ValueError('exact rational string required')
 r=Fraction(x)
 if not 0<=r<=1:raise ValueError('invalid rate')
 return r
def charges(rows,day,side,qty,price):
 """Fixture schedules only until separately verified broker schedules exist.
 Rates on premium turnover, flat fee per completed order; not per fill."""
 d=date.fromisoformat(day);positive(qty);positive(price)
 if side not in ('BUY','SELL'):raise ValueError('side')
 ordered=sorted(rows,key=lambda r:r['from'])
 last=None;matches=[]
 for r in ordered:
  a,b=map(date.fromisoformat,(r['from'],r['through']))
  if a>b or (last is not None and a<=last):raise ValueError('schedule overlap')
  last=b
  if a<=d<=b:matches.append(r)
 if len(matches)!=1:raise ValueError('fee schedule missing')
 r=matches[0]
 if r['scope']!='fixture':raise ValueError('unapproved schedule')
 flat=positive(r['flat_paise'],True);turnover=qty*price
 exchange=turnover*ratio(r['exchange']);reg=turnover*ratio(r['regulatory'])
 stt=turnover*ratio(r['stt_sell']) if side=='SELL' else 0
 stamp=turnover*ratio(r['stamp_buy']) if side=='BUY' else 0
 gst=(flat+exchange+reg)*ratio(r['gst'])
 return math.ceil(flat+exchange+reg+stt+stamp+gst)

def pool(state,requests,limits,realized_daily,realized_weekly):
 """Conservative full-premium stress, not stop-loss or gap execution promise."""
 if set(limits)!={'per_trade','daily','weekly','max_positions'}:raise ValueError('limits')
 for v in limits.values():positive(v)
 if any(type(v) is not int for v in (realized_daily,realized_weekly)):raise ValueError('loss ledger')
 cash=positive(state['cash_paise'],True);held=state['positions'];reasons=[];reserved=0
 # Reserve the entire paid premium of every open position; never assume stop execution.
 existing=sum(Fraction(v['cost_paise']) for v in held.values())
 seen=set(held)
 for r in requests:
  if set(r)!={'contract','qty','lot','premium_paise','entry_fee','exit_fee'}:raise ValueError('request schema')
  q,l,p=(positive(r[k]) for k in ('qty','lot','premium_paise'))
  if q%l:reasons.append('whole_lot')
  if not isinstance(r['contract'],str) or not r['contract']:raise ValueError('contract')
  if r['contract'] in seen:reasons.append('duplicate_or_average')
  seen.add(r['contract'])
  cost=q*p+positive(r['entry_fee'],True)+positive(r['exit_fee'],True)
  reserved+=cost
  if cost>limits['per_trade']:reasons.append('per_trade_full_premium')
 if len(seen)>limits['max_positions']:reasons.append('position_count')
 if reserved>cash:reasons.append('cash')
 exposure=existing+reserved
 if exposure>limits['daily']+min(0,realized_daily):reasons.append('daily_pool')
 if exposure>limits['weekly']+min(0,realized_weekly):reasons.append('weekly_pool')
 return {'fixture_checks_pass':not reasons,'reasons':sorted(set(reasons)),'total_premium_stress_paise':str(exposure),'execution_authority':False}

def performance(rows,scope):
 """Session-resampled descriptive uncertainty; no independent certification."""
 if scope!='fixture':raise ValueError('independent reconciled trade intake not approved')
 seen=set();days={}
 for r in rows:
  if set(r)!={'trade','session','gross_paise','fees_paise'}:raise ValueError('trade schema')
  date.fromisoformat(r['session'])
  if not isinstance(r['trade'],str) or not r['trade'] or r['trade'] in seen:raise ValueError('duplicate trade')
  seen.add(r['trade'])
  if type(r['gross_paise']) is not int:raise ValueError('gross')
  net=r['gross_paise']-positive(r['fees_paise'],True)
  days.setdefault(r['session'],[]).append(net)
 vals=[v for a in days.values() for v in a]
 if not vals:return {'trades':0,'sessions':0,'mean_net_paise':None,'execution_authority':False}
 blocks=[days[d] for d in sorted(days)]
 rng=random.Random(116);samples=[]
 for _ in range(1000):
  picked=[rng.choice(blocks) for _ in blocks]
  samples.append(sum(map(sum,picked))/sum(map(len,picked)))
 samples.sort();wins=[x for x in vals if x>0]
 return {'trades':len(vals),'sessions':len(days),'mean_net_paise':statistics.mean(vals),'net_paise':sum(vals),'session_block_bootstrap_95':[samples[25],samples[974]],'largest_winner_share':max(wins)/sum(wins) if wins else None,'net_without_largest_winner_paise':sum(vals)-max(wins,default=0),'independent_acceptance':False,'execution_authority':False}

def flags(rows):
 """Only matured synthetic classifications; never accepted forward labels."""
 seen=set();tp=fp=pos=0
 for r in rows:
  if set(r)!={'id','session','flag','outcome','scope'} or r['scope']!='fixture':raise ValueError('fixture required')
  date.fromisoformat(r['session'])
  if r['id'] in seen or type(r['flag']) is not bool or type(r['outcome']) is not bool:raise ValueError('flag row')
  seen.add(r['id']);pos+=r['outcome'];tp+=r['flag'] and r['outcome'];fp+=r['flag'] and not r['outcome']
 n=len(rows);k=tp+fp;base=pos/n if n else None;precision=tp/k if k else None
 if k:
  z=1.959963984540054;den=1+z*z/k;center=(precision+z*z/(2*k))/den;half=z*math.sqrt(precision*(1-precision)/k+z*z/(4*k*k))/den
  ci=[max(0,center-half),min(1,center+half)]
 else:ci=None
 return {'observations':n,'precision':precision,'base_rate':base,'lift':precision/base if precision is not None and base else None,'wilson_95_descriptive':ci,'accepted_flag_sessions':0,'execution_authority':False}

def backup_drill(path):
 path=Path(path);src=path/'original.db';dst=path/'restored.db'
 if src.exists() or dst.exists():raise ValueError('fresh drill paths required')
 b=Book(src,'synthetic-drill',1000000)
 try:
  b.append(Fill('one','fixture','BUY',5,5,1000,10,1));expected=b.reconcile()
  c=sqlite3.connect(dst)
  try:b.c.backup(c);assert c.execute('pragma integrity_check').fetchone()==('ok',)
  finally:c.close()
 finally:b.close()
 restored=Book(dst,'synthetic-drill',1000000)
 try:
  if restored.reconcile()!=expected:raise ValueError('restore mismatch')
  restored.append(Fill('one','fixture','BUY',5,5,1000,10,1))
  if restored.reconcile()!=expected:raise ValueError('duplicate restore')
 finally:restored.close()
 return {'restored_exactly':True,'duplicate_prevented':True,'execution_authority':False}

def verify_pins():
 h=Path(__file__).parent;root=h.parent;pins=json.loads((h/'dependencies.json').read_text())
 for n,v in pins.items():
  p=root/n
  if p.resolve()!=p or not p.is_file() or hashfile(p)!=v:raise ValueError('dependency drift')
 return len(pins)
