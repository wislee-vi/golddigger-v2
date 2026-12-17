"""Staged native ML01-04 prospective index research. No orders/admission."""
import argparse,csv,dataclasses,io,json,math,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from statistics import pstdev
from urllib.request import Request,ProxyHandler,HTTPRedirectHandler,build_opener
from zoneinfo import ZoneInfo
from adapter import artifact,typed_inputs,result,MODELS,I,H,digest,start,canonical,hashbytes,validate_ohlc
IST=ZoneInfo('Asia/Kolkata')
URL='http://127.0.0.1:8765/v2/charts/intraday'
SCOPE='prospective_index_research_only'
ROOT=Path('/var/lib/gdv2-index-replay-cycle')
DESK=Path('/var/lib/gdv2-canonical-index')
DESK_URL='http://127.0.0.1:8012/candles/'
PIN='8f59fa6249b48b7d15acc10c88b7ac4cad517baddf88c653e6c985edf8ddfbaf'
def now():return datetime.now(timezone.utc)
def bounds(d):
    begin=start(d)
    return begin,begin+(I+1)*60,begin+(I+1+H)*60
def validate_clock(p,dt):
    if dt.tzinfo is None:raise ValueError('clock timezone')
    local=dt.astimezone(IST);d=local.date().isoformat()
    lo,decision,due=bounds(d)
    if d<p['first_session'] or local.weekday()>=5 or dt.timestamp()<decision+5 or dt.timestamp()>=due:
        raise ValueError('outside native prospective issuance window')
    return d,decision,due
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def provider_request(day):
    # Start one minute early: Dhan's lower bound may exclude its endpoint.
    data={'securityId':'13','exchangeSegment':'IDX_I','instrument':'INDEX','interval':'1',
          'fromDate':day+' 09:14:00','toDate':day+' 10:16:00'}
    req=Request(URL,canonical(data).encode(),{'Content-Type':'application/json'},method='POST')
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=7) as r:
        raw=r.read(131073)
    if len(raw)>131072:raise ValueError('oversize chart body')
    return raw
def parse(raw,day):
    data=json.loads(raw);cols=[data[k] for k in ('timestamp','open','high','low','close')]
    if any(type(x) is not list for x in cols) or len({len(x) for x in cols})!=1 or len(cols[0])>90:
        raise ValueError('chart shape')
    lo,decision,due=bounds(day)
    out=[];last=0
    for t,*px in zip(*cols,strict=True):
        if type(t) not in (int,float) or not math.isfinite(t) or int(t)!=t or t%60 or t<=last or t<lo-60 or t>decision:
            raise ValueError('off-clock, duplicate or unordered provider row')
        last=t
        if not lo<=t<decision:continue
        validate_ohlc(px)
        out.append([int(t),*px])
    typed_inputs(day,out)
    return out
def desk_prefix(csv_bytes,day):
    reader=csv.reader(io.StringIO(csv_bytes.decode('utf-8-sig'),newline=''),strict=True)
    header=next(reader,[])
    required=('time','open','high','low','close')
    if any(header.count(k)!=1 for k in required):raise ValueError('desk CSV header')
    indexes=[header.index(x) for x in required]
    lo,decision,_=bounds(day);rows=[];last=0
    for row in reader:
        if len(row)!=len(header):raise ValueError('desk CSV row width')
        label,*prices=[row[i] for i in indexes]
        t=datetime.strptime(label,'%Y-%m-%d %H:%M').replace(tzinfo=IST)
        epoch=int(t.timestamp())
        if t.date().isoformat()!=day or label!=t.strftime('%Y-%m-%d %H:%M') or epoch<=last:
            raise ValueError('desk CSV lineage')
        last=epoch
        if not lo<=epoch<decision:continue
        vals=list(map(float,prices));validate_ohlc(vals);rows.append([epoch,*vals])
    typed_inputs(day,rows)
    return canonical(dict(zip(('timestamp','open','high','low','close'),zip(*rows,strict=True),strict=True))).encode()
def desk_request(day):
    if len(day)!=10 or day!=datetime.fromisoformat(day).date().isoformat():raise ValueError('desk date')
    with build_opener(ProxyHandler({}),NoRedirect()).open(Request(DESK_URL+day+'.csv',method='GET'),timeout=4) as r:
        raw=r.read(196609)
    if len(raw)>196608 or not raw.endswith(b'\n'):raise ValueError('desk CSV incomplete')
    return desk_prefix(raw,day),'desk_closed_minute_csv',hashbytes(raw)
def request(day):
    try:
        raw=provider_request(day);parse(raw,day)
        return raw,'direct_dhan_chart',hashbytes(raw)
    except (OSError,ValueError,KeyError,TypeError):
        # One read-only alternate. Never retry/rate-amplify direct provider.
        return desk_request(day)
def protocol(path=Path(__file__).with_name('protocol.json')):
    raw=path.read_bytes()
    if hashbytes(raw)!=PIN:raise ValueError('frozen prospective protocol mismatch')
    p=json.loads(raw)
    d,_=artifact()
    if p['mode']!=SCOPE or p['execution_authority'] is not False or p['model_scope']!=d['scope']:raise ValueError('research scope')
    from adapter import PIN as MODEL
    if p['model_sha256']!=MODEL or datetime.fromisoformat(p['frozen_at']).astimezone(IST).date().isoformat()>=p['first_session']:
        raise ValueError('model or protocol date')
    import re
    code=Path(__file__).read_bytes()
    normalized=re.sub(rb"(?m)^PIN='[0-9a-f]{64}'$",b"PIN='__PROTOCOL__'",code,count=1)
    if p['implementation_sha256']!=hashbytes(normalized):raise ValueError('frozen implementation checksum')
    if p['sources']!=['direct_dhan_chart','desk_closed_minute_csv'] or p['window']!=['10:16:05','10:36:00']:
        raise ValueError('issued window')
    return p
def connect(path,p):
    c=sqlite3.connect(path,timeout=2)
    c.executescript('create table if not exists protocol(pin text primary key,body text not null);create table if not exists issue(day text primary key,body text not null,sha text not null,raw blob not null,prev text not null);create table if not exists score(day text primary key,body text not null,sha text not null,prev text not null);')
    for table in ('protocol','issue','score'):
        for op in ('UPDATE','DELETE'):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'append-only'); END")
    c.execute('BEGIN IMMEDIATE')
    if not c.execute('select 1 from protocol').fetchone():
        c.execute('insert into protocol values(?,?)',(digest(p),canonical(p)))
    if c.execute('select pin,body from protocol').fetchall()!=[(digest(p),canonical(p))]:
        c.rollback();c.close();raise ValueError('ledger protocol drift')
    c.commit();return c
def verified(c,p):
    prev='0'*64;issues={}
    for d,body,h,raw,stored in c.execute('select day,body,sha,raw,prev from issue order by rowid'):
        b=json.loads(body)
        if stored!=prev or h!=digest([p,d,body,prev]) or b['raw_sha256']!=hashbytes(raw) or b['session']!=d or not b['execution_authority'] is False or b['scope']!=SCOPE:
            raise ValueError('issuance chain or source drift')
        received=datetime.fromisoformat(b['received_at']);issued=datetime.fromisoformat(b['issued_at'])
        if validate_clock(p,received)!=(d,b['decision_asof_epoch'],b['due_epoch']) or validate_clock(p,issued)!=(d,b['decision_asof_epoch'],b['due_epoch']) or issued<received:
            raise ValueError('issuance time or lineage drift')
        if b['source'] not in p['sources'] or digest(parse(raw,d))!=b['prefix_sha256'] or set(b['models'])!=set(MODELS):
            raise ValueError('typed prefix lineage drift')
        issues[d]=(b,h,raw);prev=h
    pairs={};end='0'*64
    for d,body,h,stored in c.execute('select day,body,sha,prev from score order by rowid'):
        b=json.loads(body)
        if stored!=end or h!=digest([p,d,body,end]) or d not in issues or b['issue_sha256']!=issues[d][1]:
            raise ValueError('scoring chain drift')
        pairs[d]=b;end=h
    return issues,prev,pairs,end
def issue(path,p,clock=now,fetch=request):
    d,ts,due=validate_clock(p,clock())
    with connect(path,p) as c:
        existing=verified(c,p)[0]
        if d in existing:return existing[d][0]
    loaded=fetch(d);received=clock()
    raw,source,transport_hash=loaded if isinstance(loaded,tuple) else (loaded,'direct_dhan_chart',hashbytes(loaded))
    if source not in p['sources'] or len(transport_hash)!=64:raise ValueError('market source')
    if validate_clock(p,received)!=(d,ts,due):raise ValueError('receipt crossed session boundary')
    rows=parse(raw,d)
    _,mods=artifact(); _,typed=typed_inputs(d,rows)
    models={k:{'challenger':result(k,mods[k][0].predict(q)),'baseline':result(k,mods[k][1].predict(q)),
               'typed_input_sha256':digest(dataclasses.asdict(q))} for k,q in typed.items()}
    with connect(path,p) as c:
        c.execute('BEGIN IMMEDIATE')
        existing,prev,_,_=verified(c,p)
        if d in existing:return existing[d][0]
        issued=clock()
        if issued<received or validate_clock(p,issued)!=(d,ts,due):raise ValueError('issuance missed deadline')
        b={'session':d,'decision_asof_epoch':ts,'due_epoch':due,'received_at':received.isoformat(),
           'issued_at':issued.isoformat(),'scope':SCOPE,'execution_authority':False,'independent_acceptance':False,
           'source':source,'transport_sha256':transport_hash,'raw_sha256':hashbytes(raw),'prefix_sha256':digest(rows),'models':models}
        t=canonical(b);c.execute('insert into issue values(?,?,?,?,?)',(d,t,digest([p,d,t,prev]),raw,prev))
        if validate_clock(p,clock())!=(d,ts,due):raise ValueError('issuance crossed transaction deadline')
        return b
def sealed(day):
    m=json.loads((ROOT/'manifest.json').read_bytes())
    if m['mode']!='canonical_index_candle_replay' or m['option_quotes'] is not False:raise ValueError('sealed source scope')
    meta=m['sessions'][day]['series']['nifty'];rel=f'sessions/{day}/nifty.json';f=ROOT/rel
    raw=f.read_bytes()
    if f.resolve()!=f or meta['path']!=rel or hashbytes(raw)!=meta['sha256']:raise ValueError('sealed source mismatch')
    d=json.loads(raw);rows=d['rows']; begin=start(day)
    if d['session']!=day or d['series']!='nifty' or d['timestamp_convention']!='bar start epoch seconds' or meta['rows']!=375 or any(len(r)!=5 or type(r[0]) is not int for r in rows) or [r[0] for r in rows]!=list(range(begin,begin+375*60,60)):
        raise ValueError('missing or wrong sealed candle')
    for r in rows:validate_ohlc(r[1:])
    return rows,meta['sha256']
def sealed_desk(day):
    m=json.loads((DESK/'manifest.json').read_bytes()); meta=m['sessions'][day];rel=f'sessions/{day}.json';f=DESK/rel
    raw=f.read_bytes()
    if f.resolve()!=f or meta['path']!=rel or meta['status']!='finalized' or hashbytes(raw)!=meta['archive_sha256']:raise ValueError('sealed desk source mismatch')
    d=json.loads(raw);rows=d['rows']; begin=start(day)
    if d['session']!=day or d['series']!='nifty' or d['timestamp_convention']!='bar start epoch seconds' or d['status']!='finalized' or any(len(r)!=5 or type(r[0]) is not int for r in rows) or [r[0] for r in rows]!=list(range(begin,begin+375*60,60)):
        raise ValueError('missing or wrong sealed desk candle')
    for r in rows:validate_ohlc(r[1:])
    return rows,meta['archive_sha256']
def outcome(path,p,day,clock=now,fetch=None):
    with connect(path,p) as c:
        c.execute('BEGIN IMMEDIATE')
        records,_,scores,prev=verified(c,p)
        if day in scores:return scores[day]
        b,h,raw=records[day];t=clock()
        if t.timestamp()<b['due_epoch']+5:raise ValueError('outcome not matured')
        reader=fetch if fetch is not None else (sealed_desk if b['source']=='desk_closed_minute_csv' else sealed)
        rows,seal=reader(day);prefix=parse(raw,day)
        if digest(prefix)!=b['prefix_sha256'] or rows[:I+1]!=prefix:raise ValueError('sealed prefix differs; no scored outcome')
        prices=[q[4] for q in prefix[-6:]]
        sigma=pstdev(x/y-1 for x,y in zip(prices[1:],prices))
        ret=rows[I+H][4]/prices[-1]-1;band=sigma*math.sqrt(H)
        lab='up' if ret>band else 'down' if ret<-band else 'range'
        targets={'ML01':lab,'ML02':'yes' if lab=='up' else 'no','ML03':lab=='down','ML04':prices[-1]<prices[0] and lab=='up'}
        r={'session':day,'scope':SCOPE,'execution_authority':False,'independent_acceptance':False,'scored_at':t.isoformat(),'issue_sha256':h,'label_source_sha256':seal,'label_source':b['source'],'labels':targets}
        payload=canonical(r);c.execute('insert into score values(?,?,?,?)',(day,payload,digest([p,day,payload,prev]),prev))
        return r
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('db',type=Path);a.add_argument('action',choices=['issue','score','verify']);a.add_argument('--day'); x=a.parse_args();p=protocol()
    if x.action=='issue':out=issue(x.db,p)
    elif x.action=='score':out=outcome(x.db,p,x.day)
    else:
        with connect(x.db,p) as c:
            i,_,s,_=verified(c,p);out={'issued':len(i),'matured':len(s),'automatic_promotion':False,'execution_authority':False}
    print(canonical(out))
