"""GD105 offline conditional direction study. No order or decision authority."""
import math,sqlite3,json,time,statistics as st
from collections import Counter
import numpy as np
from intraday import read,features,POINTS,splits,END,DB
from train import sample
from probability import fit
from research import vector
from tiered import digest

def context(a,i,previous=None,v=None):
    if i<60 or i>=len(a):raise ValueError('insufficient completed bars')
    p=np.array([b[4] for b in a[:i+1]],dtype=float)
    if not np.isfinite(p).all() or np.any(p<=0):raise ValueError('bad close')
    l=np.log(p);r=np.diff(l);sd=max(float(np.sqrt(np.mean(r[-60:]**2))),1e-8)
    out=[]
    for w in (5,15,30,60,120):
        n=min(w,i);q=r[-n:];x=l[-n-1:];t=np.arange(len(x),dtype=float);t-=t.mean()
        slope=float(t@(x-x.mean())/(t@t))
        out.extend((float(q.sum()/(sd*math.sqrt(n))),float(q.sum()/max(np.abs(q).sum(),1e-12)),slope/sd*math.sqrt(n),float(np.mean(q>0)-np.mean(q<0))))
    # Two nonoverlapping 15-minute structures, only completed OHLC.
    old=a[i-29:i-14];new=a[i-14:i+1]
    out.extend((math.log(max(b[2] for b in new)/max(b[2] for b in old))/sd,
                math.log(min(b[3] for b in new)/min(b[3] for b in old))/sd,
                float((r[-5:].mean()-r[-30:-5].mean())/sd),
                float((l[-1]-l[0])/(sd*math.sqrt(i))),
                i/375.))
    if previous is not None:
        if not math.isfinite(previous) or previous<=0:raise ValueError('bad previous close')
        out.extend((math.log(a[0][1]/previous)/sd,math.log(p[-1]/previous)/(sd*math.sqrt(i))))
    if v is not None:
        q=np.log(np.array([b[4] for b in v[:i+1]],dtype=float));vr=np.diff(q);vs=max(float(np.sqrt(np.mean(vr[-60:]**2))),1e-8)
        out.extend(float(vr[-w:].sum()/(vs*math.sqrt(w))) for w in (5,15,60))
        out.append(float(np.dot(r[-60:],vr[-60:])/(max(np.linalg.norm(r[-60:])*np.linalg.norm(vr[-60:]),1e-20))))
    return [float(np.clip(x,-10,10)) for x in out]

def collect():
    groups=[];paired=[];skips=[];prev=None
    with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
        c.execute('begin')
        days=[r[0] for r in c.execute("select session from coverage where series='nifty' and session<? order by session",(END,))]
        for d in days:
            a=read(c,d,'nifty')
            if a is None:skips.append(d);prev=None;continue
            v=read(c,d,'vix');g=[]
            for i in POINTS:
                s=sample(d,{j:b[4] for j,b in enumerate(a)},i);s.update(i=i,x=features(a,i),eligible_reversal=s['prices'][-1]<s['prices'][0]);s['context']=context(a,i)
                if prev is not None:s['overnight']=context(a,i,prev)
                if v is not None:s['context_vix']=context(a,i,v=v)
                g.append(s)
            groups.append(g)
            if v is not None:paired.append(g)
            prev=a[-1][4]
    return groups,paired,skips

def moving(rows):return [s for s in rows if s['labels']['ML01'] in ('up','down')]
def arr(rows,key):
    return np.array([vector(s) if key=='gd104' else s[key] for s in rows]),np.array([int(s['labels']['ML01']=='up') for s in rows],dtype=int)
def mapping(x,mean,scale):
    z=np.clip((x-mean)/scale,-5,5);t=.75*np.tanh(z)
    # Explicit bounded trigonometric feature map; classical simulation, not quantum hardware.
    return np.column_stack((np.sin(2*t),np.cos(2*t)))
def score(p,y):
    return -math.log(max(p if y else 1-p,1e-15))
def experiment(groups,keys):
    out={k:[] for k in ('prior',*keys)};fits=[]
    for tr,ca,ev in splits(groups):
        assert max(s['matured'] for s in tr)+30<min(s['t'] for s in ca) and max(s['matured'] for s in ca)+30<min(s['t'] for s in ev)
        a,b,c=map(moving,(tr,ca,ev));assert a and b and c
        y=np.array([int(s['labels']['ML01']=='up') for s in a]);v=np.array([int(s['labels']['ML01']=='up') for s in b]);u=np.array([int(s['labels']['ML01']=='up') for s in c])
        prior=(int(y.sum())+1)/(len(y)+2)
        probs={'prior':np.full(len(c),prior)}
        for key in keys:
            base=key.removesuffix('_mapped');x,_=arr(a,base);z,_=arr(b,base);e,_=arr(c,base)
            if key.endswith('_mapped'):
                mean=x.mean(axis=0);scale=np.maximum(x.std(axis=0),1e-8);x,z,e=(mapping(q,mean,scale) for q in (x,z,e))
            model=fit(x,y,z,v,2);assert model==fit(x,y,z,v,2)
            probs[key]=model.predict(e)[:,1];fits.append({'key':key,'eval_first':ev[0]['day'],'lambda':model.lam,'state_sha256':digest(model.__dict__)})
        for k,p in probs.items():
            for s,q,t in zip(c,p,u):
                assert math.isfinite(q) and 0<q<1
                out[k].append({'day':s['day'],'minute':s['i'],'y':int(t),'p':float(q),'loss':score(q,t),'brier':float((q-t)**2),'fold':ev[0]['day']})
    def summary(a):
        return {'n':len(a),'logloss':st.mean(x['loss'] for x in a),'brier':st.mean(x['brier'] for x in a),'accuracy_at_half':st.mean(int((x['p']>=.5)==x['y']) for x in a)}
    return {'summary':{k:summary(a) for k,a in out.items()},'predictions':out,'fits':fits}
def main():
    t=time.monotonic();g,p,skip=collect();return {'scope':'retrospective conditional direction only, known development archive','sessions':len(g),'paired_vix_sessions':len(p),'skipped':skip,'index':experiment(g,('gd104','context','context_mapped')),'paired':experiment(p,('gd104','context','context_vix','context_vix_mapped')),'seconds':time.monotonic()-t,'production_certified':False,'promotion':False,'execution_authority':False,'independent_holdout':False}
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,allow_nan=False))
