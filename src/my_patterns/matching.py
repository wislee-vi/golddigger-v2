from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json, os, re, stat

FILENAME=re.compile(r'tradebook-(\d{4}-\d{2}-\d{2})\.json\Z')
SYMBOL=re.compile(r'NIFTY\d[A-Z0-9]{4,28}([CP]E)\Z')
ID=re.compile(r'[A-Za-z0-9_-]{1,64}\Z')
@dataclass(frozen=True)
class Fill:
    key: tuple
    at: datetime
    side: str
    qty: int
    price: Decimal
    trade: str
    order: str

def load(path):
    files=sorted((f for f in Path(path).iterdir() if FILENAME.fullmatch(f.name)),key=lambda f:f.name)
    if not files or len(files)>180: raise ValueError('archive coverage')
    seen={}; dates=set(); total=0
    for f in files:
        day=date.fromisoformat(FILENAME.fullmatch(f.name)[1])
        fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):raise ValueError('not regular')
            raw=handle.read(1000001)
        if len(raw)>1000000:raise ValueError('archive cap')
        rows=json.loads(raw,parse_float=Decimal)
        if not isinstance(rows,list) or len(rows)>5000:raise ValueError('invalid rows')
        dates.add(day)
        for r in rows:
            symbol=str(r.get('tradingsymbol',''))
            m=SYMBOL.fullmatch(symbol)
            if r.get('exchange')!='NFO' or not m:continue
            at=datetime.fromisoformat(r.get('fill_timestamp') or r['exchange_timestamp'])
            if at.tzinfo is not None or at.date()!=day:raise ValueError('unexpected execution clock')
            token=str(r['instrument_token']); product=r['product']; trade=str(r['trade_id']); order=str(r['order_id'])
            qty=r['quantity']; price=Decimal(str(r['average_price'])); side=r['transaction_type']
            if not all(ID.fullmatch(x) for x in (token,trade,order)) or product not in ('NRML','MIS') or side not in ('BUY','SELL') or type(qty) is not int or not 0<qty<=1000000 or not price.is_finite() or not 0<price<=1000000:
                raise ValueError('invalid fill')
            fill=Fill((token,symbol,product,m[1]),at,side,qty,price,trade,order)
            k=(day,trade,token)
            if k in seen and fill!=seen[k]:raise ValueError('conflicting duplicate')
            seen[k]=fill
            total+=1
            if total>50000:raise ValueError('row cap')
    return list(seen.values()),dates

def gap(a,b,days):
    at=a
    while at<=b:
        if at.weekday()<5 and at not in days:return True
        at+=timedelta(days=1)
    return False

def episodes(fills,days):
    groups=defaultdict(list)
    for f in fills:groups[f.key].append(f)
    out=[]; excluded=Counter()
    for key,rs in groups.items():
        sides=defaultdict(set)
        for f in rs:sides[f.at].add(f.side)
        if any(len(s)>1 for s in sides.values()):
            excluded['ambiguous_timestamps']+=1;continue
        rs.sort(key=lambda f:(f.at,f.trade))
        held=0; first=None; acc=[]; found=[]; ambiguous=False
        for f in rs:
            if not held:first=f
            held+=f.qty if f.side=='BUY' else -f.qty
            if held<0:ambiguous=True;break
            acc.append(f)
            if held==0:
                if gap(first.at.date(),f.at.date(),days):excluded['archive_gap']+=1
                else:found.append((first.at,f.at,key[-1],tuple(acc)))
                acc=[]
        if ambiguous:excluded['unmatched_contract']+=1;continue
        if held:excluded['open_episode']+=1
        out.extend(found)
    return sorted(out,key=lambda a:(a[0],a[1],a[2]),reverse=True),excluded
