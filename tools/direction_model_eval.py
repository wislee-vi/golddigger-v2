# Independent checks, 2026-12-17. Inputs: wislee-vi/market-data branches data/nifty-vix-1m (NIFTY 1m) and results/golddigger-full-test-1..4.
# Set GDV2_ROOT (this repo), MD_ROOT (market-data checkout with dhan/nifty_1m.json.xz and results/).
import os
GDV2_ROOT=os.environ.get('GDV2_ROOT','.'); MD_ROOT=os.environ.get('MD_ROOT','../market-data')
import json,lzma,math,statistics as st,datetime as dt,collections,sys
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
art=json.load(open(GDV2_ROOT+'/src/forecast/model.json'))
CL=art['classes']; H=(5,15,30,60,120)
def prob(spec,x):
    z=[max(-4,min(4,(v-m)/s)) for v,(m,s) in zip(x,spec['stats'])]
    lg=[sum(a*b for a,b in zip(w,(1.,*z))) for w in spec['weights']]
    pk=max(lg); p=[math.exp(a-pk) for a in lg]; t=sum(p)
    sc=[(a/t)**(1/spec['temperature']) for a in p]; s=sum(sc); return [a/s for a in sc]
raw=json.load(lzma.open(MD_ROOT+'/dhan/nifty_1m.json.xz','rt'))
ts,cl=raw['timestamp'],raw['close']
days=collections.defaultdict(dict)
for t,c in zip(ts,cl):
    d=dt.datetime.fromtimestamp(t,IST)
    if d.weekday()>=5: continue
    m=d.hour*60+d.minute-(9*60+15)
    if 0<=m<375: days[d.date()][m]=c
print('days',len(days),min(days),max(days),file=sys.stderr)
rows=[]  # (year,h,probs,label,baseline_label)
for day,b in days.items():
    if len(b)<370: continue
    for i in range(61,375,3):
        if any(k not in b for k in range(i-60,i+1)): continue
        rr=[b[k]/b[k-1]-1 for k in range(i-59,i+1)]
        sg=st.pstdev(rr[-5:]); sc=st.pstdev(rr)
        x=(math.log((sg+1e-5)/(sc+1e-5)),math.log1p(sc*10000),sum(rr[-5:])/(sc+1e-5),i/375)
        lastfive=b[i]/b[i-5]-1
        for h in H:
            j=i+h
            if j>=375 or j not in b: continue
            band=sg*math.sqrt(h)
            lab=lambda d_:'up' if d_>band else 'down' if d_<-band else 'range'
            p=prob(art['models'][str(h)],x)
            rows.append((day.year,h,p,lab(b[j]/b[i]-1),lab(lastfive)))
print('evaluations',len(rows),file=sys.stderr)
import pickle; pickle.dump(rows,open(os.environ.get('ROWS_PKL','/tmp/dir_rows.pkl'),'wb'))
