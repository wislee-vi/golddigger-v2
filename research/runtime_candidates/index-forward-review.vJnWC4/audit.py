"""Read-only directional forecast evidence. Never certification, quotes or trades."""
import argparse,datetime as dt,hashlib,json,math,sqlite3
from pathlib import Path
F=Path('/srv/gdv2-desk-forecast')
L=Path('/var/lib/gdv2-desk-forecast')
PIN=Path(__file__).with_name('freeze.json')
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
NAMES=('forecast.py','forward.py','kernel.py','model.json','kernel.json')
J={'forward':('predictions','outcomes','scored','probs','model_correct','baseline_correct'),
   'paired':('paired','judged','at','classical','class_ok','kernel_ok')}
H={5,15,30,60,120}
K=('up','down','range')
def bounded(p):
    if p.resolve()!=p:raise ValueError('unsafe source path')
    return p.read_bytes()
def hash_bytes(x):return hashlib.sha256(x).hexdigest()
def digest(x):return hash_bytes(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def rows(c,t):return list(c.execute(f'SELECT rowid,* FROM {t} ORDER BY rowid'))
def cutoff(day):
    return int(dt.datetime.combine(dt.date.fromisoformat(day),dt.time(9,15),IST).timestamp())
def conn(name):
    p=L/(name+'.sqlite3')
    if p.resolve()!=p:raise ValueError('unsafe ledger path')
    return sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=4)
def read(c,spec):
    c.execute('BEGIN')
    if c.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('ledger integrity')
    for t in spec[:2]:
        for mutation in ('update','delete'):
            trigger=c.execute('select sql from sqlite_master where type=? and name=? and tbl_name=?',('trigger',f'{t}_no_{mutation.upper()}',t)).fetchone()
            if not trigger or f'BEFORE {mutation.upper()} ON {t}' not in trigger[0] or "RAISE(ABORT,'append-only')" not in trigger[0]:raise ValueError('append guard missing')
    return [rows(c,t) for t in spec[:2]]
def sources():return {n:hash_bytes(bounded(F/n)) for n in NAMES}
def fits(name):
    m=json.loads(bounded(F/('model.json' if name=='forward' else 'kernel.json')))
    return {int(h):x['fit_sha256'] for h,x in (m['models'] if name=='forward' else m).items()}
def freeze(first,now):
    if now>=cutoff(first):raise ValueError('freeze must precede the first market session')
    p={'first_session':first,'frozen_at':now,'sources':sources(),'ledgers':{}}
    for name,spec in J.items():
        with conn(name) as c:
            raw=read(c,spec)
            if any(v[2]>=cutoff(first) for v in raw[0]):raise ValueError('holdout already contaminated')
            p['ledgers'][name]=[{'count':len(rs),'digest':digest(rs)} for rs in raw]
    return p
def prob(s):
    p=json.loads(s)
    if set(p)!=set(K) or not all(type(x) in (float,int) and 0<=x<=1 for x in p.values()) or not math.isclose(sum(p.values()),1,abs_tol=1e-7):raise ValueError('invalid probability')
    return p
def verdict(name,raw,fit,first,now):
    spec=J[name]; predictions,outcomes=raw
    c0=['id','day','horizon','issued','origin','target','price','band','baseline','probs'] if name=='forward' else ['id','day','horizon','origin','target','issued','price','band','classical','kernel']
    ps={}; out={}; coalesced=set()
    for row in predictions:
        r=dict(zip(c0,row[1:],strict=True))
        local=dt.datetime.fromtimestamp(r['day'],IST)
        if r['day']<cutoff(first):continue
        h,i,j,t=r['horizon'],r['origin'],r['target'],r['issued'];d=r['day']
        if (h not in H or j!=i+h or not 5<=i<j<375 or local.weekday()>4 or d!=cutoff(local.date().isoformat()) or
          not d+(i+1)*60<=t<d+(j+1)*60 or t>now or r['id']!=f"{d}:{i}:{h}:{fit[h]}" or
          not math.isfinite(r['price']) or r['price']<=0 or not math.isfinite(r['band']) or r['band']<0):raise ValueError('prediction clock or build invalid')
        prob(r[spec[3]])
        if name=='paired':prob(r['kernel'])
        elif r['baseline'] not in K:raise ValueError('invalid baseline')
        ps[r['id']]=r
    known={x[1] for x in predictions}
    for _,k,t,y,a,b in outcomes:
        if k not in known:raise ValueError('orphan outcome')
        if k not in ps:continue
        p=ps[k]; baseline=p['baseline'] if name=='forward' else max(K,key=prob(p['kernel']).__getitem__)
        if not p['day']+(p['target']+1)*60+5<=t<=now or y not in K or a!=int(max(K,key=prob(p[spec[3]]).__getitem__)==y) or b!=int(baseline==y):raise ValueError('outcome clock or score invalid')
        out[k]=(a,b);coalesced.add(p['day'])
    by={}
    for k,p in ps.items():
        h=str(p['horizon']); q=by.setdefault(h,dict(issued=0,scored=0,classical_correct=0,comparator_correct=0))
        q['issued']+=1
        if k in out:
            a,b=out[k];q['scored']+=1;q['classical_correct']+=a;q['comparator_correct']+=b
    date=lambda d:dt.datetime.fromtimestamp(d,IST).date().isoformat()
    return dict(issued=len(ps),scored=len(out),sessions_with_predictions=sorted({date(p['day']) for p in ps.values()}),sessions_with_scored_predictions=sorted(map(date,coalesced)),by_horizon=by)
def audit(p,now):
    if p['sources']!=sources() or p['frozen_at']>=cutoff(p['first_session']):raise ValueError('source build drift or invalid freeze')
    result={}
    for name,spec in J.items():
        with conn(name) as c:
            raw=read(c,spec)
            for rs,prefix in zip(raw,p['ledgers'][name],strict=True):
                n=prefix['count']
                if len(rs)<n or digest(rs[:n])!=prefix['digest']:raise ValueError('frozen ledger prefix changed')
            result[name]=verdict(name,raw,fits(name),p['first_session'],now)
    return {'scope':'index_direction_only_existing_shadow_forecasts','first_session':p['first_session'],'journals':result,'gd112_credit':False,'option_fills':None,'production_certified':False,'execution_authority':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--freeze');p.add_argument('--historical-smoke',action='store_true');a=p.parse_args()
    now=int(dt.datetime.now(dt.timezone.utc).timestamp())
    if a.freeze:
        print(json.dumps(freeze(a.freeze,now),sort_keys=True))
    elif a.historical_smoke:
        print(json.dumps({'smoke_only':True,'journals':{name:verdict(name,read(conn(name),spec),fits(name),'2026-12-16',now) for name,spec in J.items()}},sort_keys=True))
    else:print(json.dumps(audit(json.loads(bounded(PIN)),now),sort_keys=True))
