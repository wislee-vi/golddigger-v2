# Independent checks, 2026-12-17. Inputs: wislee-vi/market-data branches data/nifty-vix-1m (NIFTY 1m) and results/golddigger-full-test-1..4.
# Set GDV2_ROOT (this repo), MD_ROOT (market-data checkout with dhan/nifty_1m.json.xz and results/).
import os
GDV2_ROOT=os.environ.get('GDV2_ROOT','.'); MD_ROOT=os.environ.get('MD_ROOT','../market-data')
import json,lzma,math,statistics as st,datetime as dt,csv,random,collections
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
art=json.load(open(GDV2_ROOT+'/src/forecast/model.json'))
def prob(spec,x):
    z=[max(-4,min(4,(v-m)/s)) for v,(m,s) in zip(x,spec['stats'])]
    lg=[sum(a*b for a,b in zip(w,(1.,*z))) for w in spec['weights']]
    pk=max(lg); p=[math.exp(a-pk) for a in lg]; t=sum(p)
    sc=[(a/t)**(1/spec['temperature']) for a in p]; s=sum(sc); return [a/s for a in sc]
raw=json.load(lzma.open(MD_ROOT+'/dhan/nifty_1m.json.xz','rt'))
days=collections.defaultdict(dict)
for t,c in zip(raw['timestamp'],raw['close']):
    d=dt.datetime.fromtimestamp(t,IST); m=d.hour*60+d.minute-555
    if 0<=m<375: days[d.date().isoformat()][m]=c
T=list(csv.DictReader(open(MD_ROOT+'/results/golddigger-full-test-4/golddigger_full_test_4_trades.csv')))
out=[]
for r in T:
    b=days.get(r['date']); h,mn=map(int,r['entry_time'].split(':')); i=h*60+mn-555-1  # last CLOSED bar before entry
    if not b or i<61 or any(k not in b for k in range(i-60,i+1)): continue
    rr=[b[k]/b[k-1]-1 for k in range(i-59,i+1)]; sg=st.pstdev(rr[-5:]); sc=st.pstdev(rr)
    x=(math.log((sg+1e-5)/(sc+1e-5)),math.log1p(sc*10000),sum(rr[-5:])/(sc+1e-5),i/375)
    pr=prob(art['models']['30'],x)[2]
    p0=float(r['pnl_0pct']); p2=float(r['pnl_2pct'])
    out.append((r['date'],pr,p0,(p0-p2)/2,r['bot']))
print('trades matched',len(out),'of',len(T))
random.seed(5)
def net(rows,s): return sum(p0-k*s for _,_,p0,k,_ in rows)
srt=sorted(out,key=lambda z:z[1]); n=len(srt); th=[srt[n//3][1],srt[2*n//3][1]]
bk={'low P(range) [moving]':[z for z in out if z[1]<th[0]],'mid':[z for z in out if th[0]<=z[1]<th[1]],'high P(range) [calm]':[z for z in out if z[1]>=th[1]]}
print(f"tercile cut points P(range): {th[0]:.3f} {th[1]:.3f}")
for name,rows in bk.items():
    print(f"{name:24s} n={len(rows):4d} avg pnl@0%={net(rows,0)/len(rows):7.0f}  @0.5%={net(rows,.5)/len(rows):7.0f}  @1%={net(rows,1)/len(rows):7.0f}")
for y in('2025','2026'):
    print(y,' | '.join(f"{nm[:8]} {net([z for z in rows if z[0].startswith(y)],.5)/max(1,len([z for z in rows if z[0].startswith(y)])):6.0f}" for nm,rows in bk.items()))
# bootstrap difference calm - moving at 0% and 0.5%
def boot(s):
    a=bk['high P(range) [calm]']; c=bk['low P(range) [moving]']; d=[]
    for _ in range(4000):
        x=random.choices(a,k=len(a)); y=random.choices(c,k=len(c))
        d.append(net(x,s)/len(x)-net(y,s)/len(y))
    d.sort(); return sum(d)/len(d),d[100],d[3900]
for s in(0,.5):
    m,lo,hi=boot(s); print(f"calm minus moving, avg ₹/trade @{s}% slippage: {m:7.0f}  95% CI [{lo:.0f}, {hi:.0f}]")
