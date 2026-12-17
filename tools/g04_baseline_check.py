# G04 baseline check: run from a checkout of wislee-vi/market-data. Usage: python3 g04_baseline_check.py [target] [stop]
# Unconditioned ATM far-month entry at 09:30, +3%/-5% default, real Dhan 15m candles. Not the production signal: it measures the cost drag any strategy must beat.
import lzma,json,datetime as dt,random,statistics as st,glob,math,sys
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
DM=json.load(open('maps/daymap2.json'))
T=float(sys.argv[1]) if len(sys.argv)>1 else .03; S=float(sys.argv[2]) if len(sys.argv)>2 else .05
# bars[(day,side)] -> list of (hhmm,o,h,l,c) at ATM offset 0, far monthly
bars={}
for fn in sorted(glob.glob('dhan/intra_far_*.jsonl.xz'))+sorted(glob.glob('dhan/intra_put_far_*.jsonl.xz')):
    for line in lzma.open(fn,'rt'):
        j=json.loads(line)
        if 'err' in j or j.get('off')!=0 or j.get('code')!=2: continue
        for side in('ce','pe'):
            a=j.get(side)
            if not a: continue
            for i,ts in enumerate(a['timestamp']):
                t=dt.datetime.fromtimestamp(ts,IST); day=t.date().isoformat()
                if day!=j['d'] or day not in DM: continue
                bars.setdefault((day,side),{})[t.strftime('%H:%M')]=(a['open'][i],a['high'][i],a['low'][i],a['close'][i])
def trade(day,side,slip):
    b=bars.get((day,side))
    if not b or '09:30' not in b: return None
    ks=sorted(k for k in b if '09:30'<=k<='15:15')
    entry=b['09:30'][3]*(1+slip)
    if entry<=0: return None
    tgt,stp=entry*(1+T),entry*(1-S); exit_=None
    for k in ks[1:]:
        o,h,l,c=b[k]
        if l<=stp: exit_=min(stp,o) ;break     # stop checked first (conservative)
        if h>=tgt: exit_=max(tgt,o) ;break
    if exit_ is None: exit_=b[ks[-1]][3]
    exit_*=(1-slip)
    lot=DM[day]['lot']; qty=lot
    gross=(exit_-entry)*qty
    fees=40+0.001*exit_*qty+0.0005*(entry+exit_)*qty*0   # brokerage + STT on sell premium
    return gross-fees
days=sorted({d for d,_ in bars})
print('days with ATM bars',len(days),days[0],days[-1])
random.seed(7)
def boot(x,n=4000):
    m=[st.mean(random.choices(x,k=len(x))) for _ in range(n)]; m.sort(); return m[int(.025*n)],m[int(.975*n)]
for slip in(0,.005,.01,.02):
    res={}
    for side in('ce','pe'):
        res[side]=[(d,trade(d,side,slip)) for d in days]; res[side]=[(d,v) for d,v in res[side] if v is not None]
    rnd=[]
    for d in days:
        s=random.choice(('ce','pe')); v=trade(d,s,slip)
        if v is not None: rnd.append(v)
    out=[]
    for name,x in (('call-only',[v for _,v in res['ce']]),('put-only',[v for _,v in res['pe']]),('random-side',rnd)):
        lo,hi=boot(x); out.append(f"{name}: n={len(x)} mean={st.mean(x):8.0f} 95%CI[{lo:7.0f},{hi:7.0f}] win={sum(v>0 for v in x)/len(x):.0%}")
    print(f"slip/side={slip:.1%} | "+" | ".join(out))
