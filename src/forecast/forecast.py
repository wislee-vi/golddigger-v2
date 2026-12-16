import hashlib,json,math,os,statistics,tempfile,sqlite3
from forward import checkpoint
from kernel import run as compare_models
from decision import publish as publish_decision
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,HTTPRedirectHandler,ProxyHandler,build_opener
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')
H=(5,15,30,60,120)
URL='http://127.0.0.1:8765/v2/charts/intraday'
OUT=Path('/var/www/desk-v2/handover/gdv2-forecast/status.json')
PIN='ddf8bdbe7d37123fd6c3f827af5f78987a07fedd4890f0c841df895673a00497'

def probability(spec,x):
    z=[max(-4,min(4,(v-m)/s)) for v,(m,s) in zip(x,spec['stats'],strict=True)]
    logits=[sum(a*b for a,b in zip(w,(1.,*z),strict=True)) for w in spec['weights']]
    peak=max(logits)
    p=[math.exp(a-peak) for a in logits]
    total=sum(p)
    scaled=[(a/total)**(1/spec['temperature']) for a in p]
    return [a/sum(scaled) for a in scaled]

def base(reason):
    return {'status':reason,'mode':'direction_shadow_only','execution_allowed':False,'as_of':None,'forecasts':{}}

def infer(raw,artifact,now,observer=None):
    local=now.astimezone(IST)
    op=local.replace(hour=9,minute=15,second=0,microsecond=0)
    start=int(op.timestamp())
    ts=raw['timestamp']; o=raw['open']; h=raw['high']; l=raw['low']; c=raw['close']
    if len({len(ts),len(o),len(h),len(l),len(c)})!=1 or len(ts)>376:raise ValueError('bar shape')
    day={}
    for t,a,b,d,e in zip(ts,o,h,l,c,strict=True):
        if type(t) not in (int,float) or not math.isfinite(t) or int(t)!=t or (int(t)-start)%60 or not start<=t<start+375*60: raise ValueError('bar epoch')
        t=int(t)
        if not all(type(v) in (int,float) and math.isfinite(v) for v in (a,b,d,e)) or not 0<d<=min(a,e)<=max(a,e)<=b:raise ValueError('bad OHLC')
        if t+65>now.timestamp():continue
        i=(t-start)//60
        if i in day:raise ValueError('duplicate bar')
        day[i]=e
    if observer is not None: observer.update(bars=day,start=start,stats=None)
    if local.weekday()>=5 or not 0<=now.timestamp()-start<375*60:return base('market_closed')
    if not day:return base('awaiting_closed_candles')
    i=max(day); closed=start+60*(i+1)
    lo=max(0,i-60)
    if now.timestamp()-closed>150:return base('stale_candles')
    if i<5 or any(k not in day for k in range(lo,i+1)):return base('candle_gap_or_warmup')
    rr=[day[k]/day[k-1]-1 for k in range(lo+1,i+1)]
    sigma=statistics.pstdev(rr[-5:]); scale=statistics.pstdev(rr)
    x=(math.log((sigma+1e-5)/(scale+1e-5)),math.log1p(scale*10000),sum(rr[-5:])/(scale+1e-5),i/375)
    out=base('forecast_available')
    out['as_of']=datetime.fromtimestamp(closed,IST).isoformat()
    for minutes in H:
        if i+minutes>=375:continue
        p=probability(artifact['models'][str(minutes)],x)
        idx=max(range(3),key=p.__getitem__)
        out['forecasts'][str(minutes)]={'p':dict(zip(artifact['classes'],p,strict=True)),
          'view':artifact['classes'][idx] if p[idx]>=.60 else 'unclear'}
    if not out['forecasts']:out['status']='no_horizon_before_close'
    if observer is not None: observer['stats']=(i,sigma,day[i]/day[i-5]-1)
    return out

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def collect(now):
    date=now.astimezone(IST).date().isoformat()
    data={'securityId':'13','exchangeSegment':'IDX_I','instrument':'INDEX','interval':'1','fromDate':date+' 09:15:00','toDate':date+' 15:30:00'}
    req=Request(URL,json.dumps(data).encode(),{'Content-Type':'application/json'},method='POST')
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=7) as rsp:
        raw=rsp.read(262145)
    if len(raw)>262144:raise ValueError('oversize response')
    return json.loads(raw)

def main():
    raw=Path(__file__).with_name('model.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError('model checksum')
    artifact=json.loads(raw)
    if artifact['purpose']!='direction_shadow_only' or artifact['classes']!=['up','down','range'] or set(artifact['models'])!=set(map(str,H)):raise ValueError('bad model manifest')
    now=datetime.now(timezone.utc)
    local=now.astimezone(IST)
    observed={}
    out=base('market_closed')
    if local.weekday()<5 and '09:21'<=local.strftime('%H:%M')<'15:36':
        observed={}
        try:
            candles=collect(now)
            receipt=datetime.now(timezone.utc)
            out=infer(candles,artifact,receipt,observed)
        except (OSError,ValueError,KeyError,TypeError):
            observed={}
            out=base('market_data_unavailable')
        if observed:
            try:
                out['scorecard']=checkpoint(observed['bars'],observed['start'],int(receipt.timestamp()),out,observed['stats'],artifact)
            except (OSError,sqlite3.Error,ValueError):
                out['scorecard_unavailable']=True
            try:
                out['challenger']=compare_models(observed['bars'],observed['start'],int(receipt.timestamp()),out,observed['stats'])
            except (OSError,ValueError,KeyError,sqlite3.Error):
                out['challenger_unavailable']=True
    if local.strftime("%H:%M")>="15:36" and OUT.is_file():return
    try:publish_decision(out,observed,datetime.now(timezone.utc))
    except (OSError,ValueError,KeyError,TypeError):pass
    fd,tmp=tempfile.mkstemp(prefix='.forecast-',dir=OUT.parent)
    try:
        with os.fdopen(fd,'w') as f:
            f.write(json.dumps(out,allow_nan=False)+'\n');f.flush();os.fchmod(f.fileno(),0o644)
        os.replace(tmp,OUT)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
if __name__=='__main__':main()
