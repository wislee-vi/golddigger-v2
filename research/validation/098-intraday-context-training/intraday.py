"""Fixed session-grouped, nonoverlapping intraday research, never execution authority."""
import math,statistics as st,sqlite3,json,time,bisect,hashlib
from datetime import datetime
from collections import Counter,defaultdict
from pathlib import Path
from train import sample,DB,H
from expanded import END,TRAIN,CAL,EVAL,SPAN,KEYS
from challenger import CL,THRESHOLD,cross,softmax
from tiered import digest
POINTS=tuple(range(60,331,30)); STRENGTH=8.; POWER=(.25,.5,1.)
def read(c,d,series):
 start=int(datetime.fromisoformat(d+'T09:15:00+05:30').timestamp());a=c.execute('select end,o,h,l,c from index_bars where series=? and session=? and window=1 order by end',(series,d)).fetchall()
 if len(a)!=375 or any(t!=start+(j+1)*60 or not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h for j,(t,o,h,l,c) in enumerate(a)):return None
 return a
def features(a,i):
 p=[r[4] for r in a[i-60:i+1]];r=[math.log(y/x) for x,y in zip(p,p[1:])];v=[]
 for w in (5,15,30,60):
  q=r[-w:];s=sum(q);travel=sum(map(abs,q));bars=a[i-w+1:i+1];hi=max(b[2] for b in bars);lo=min(b[3] for b in bars)
  v.extend((s,st.pstdev(q),s/travel if travel else 0.,(p[-1]-lo)/(hi-lo) if hi>lo else .5,math.log(hi/lo)))
 return v

def make_day(d,a,v=None):
 prices={i:r[4] for i,r in enumerate(a)};out=[]
 for i in POINTS:
  s=sample(d,prices,i);s['i']=i;s['x']=features(a,i);s['eligible_reversal']=s['prices'][-1]<s['prices'][0]
  if v is not None:
   p=[x[4] for x in v[i-60:i+1]];s['vix']=[math.log(p[-1]),math.log(p[-1]/p[-6]),math.log(p[-1]/p[0])]
  out.append(s)
 return out

def collect():
 groups=[];paired=[];skipped=[]
 with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
  c.execute('begin');dates=[r[0] for r in c.execute("select session from coverage where series='nifty' and regular_count=375 and session<? order by session",(END,))];vdates={r[0] for r in c.execute("select session from coverage where series='vix' and regular_count=375 and session<?",(END,))}
  for d in dates:
   a=read(c,d,'nifty')
   if a is None:skipped.append(d);continue
   v=read(c,d,'vix') if d in vdates else None;s=make_day(d,a,v);groups.append(s)
   if v is not None:paired.append(s)
 return groups,paired,skipped

def splits(groups):
 for i in range(0,len(groups)-SPAN+1,SPAN):
  g=groups[i:i+SPAN];yield tuple(s for day in g[:TRAIN] for s in day),tuple(s for day in g[TRAIN+1:TRAIN+1+CAL] for s in day),tuple(s for day in g[TRAIN+CAL+2:] for s in day)
def qprior(counts,classes):return [(counts[y]+1)/(sum(counts.values())+len(classes)) for y in classes]
def fit(k,tr,ca,use_vix):
 if max(s['matured'] for s in tr)>=min(s['t'] for s in ca):raise ValueError('temporal overlap')
 classes=CL[k];pool=[s for s in tr if k!='ML04' or s['eligible_reversal']];global_p=qprior(Counter(s['labels'][k] for s in pool),classes);counters=defaultdict(Counter)
 for s in pool:counters[s['i']][s['labels'][k]]+=1
 priors={i:tuple((counters[i][y]+STRENGTH*p)/(sum(counters[i].values())+STRENGTH) for y,p in zip(classes,global_p)) for i in POINTS}
 def vec(s):return s['x']+(s['vix'] if use_vix else [])
 cuts=[]
 for col in zip(*(vec(s) for s in pool)):
  a=sorted(col);cuts.append(tuple(a[len(a)*j//5] for j in range(1,5)))
 bins=[[Counter() for _ in classes] for _ in cuts];totals=Counter()
 for s in pool:
  y=classes.index(s['labels'][k]);totals[y]+=1
  for j,(v,c) in enumerate(zip(vec(s),cuts)):bins[j][y][bisect.bisect_right(c,v)]+=1
 def prior(s):return (.999999,.000001) if k=='ML04' and not s['eligible_reversal'] else priors[s['i']]
 def infer(s,power):
  p=prior(s)
  if k=='ML04' and not s['eligible_reversal']:return p
  z=[math.log(x) for x in p]
  for j,(v,c) in enumerate(zip(vec(s),cuts)):
   b=bisect.bisect_right(c,v)
   for y in range(len(classes)):z[y]+=power*math.log((bins[j][y][b]+1)/(totals[y]+5))
  return softmax(z)
 # Calibration only. Prior is a legitimate fallback, not an accepted trade signal.
 candidates=(0.,)+POWER;loss={w:sum(cross(prior(s) if not w else infer(s,w),classes.index(s['labels'][k])) for s in ca) for w in candidates};w=min(candidates,key=lambda a:(loss[a],a))
 state={'classes':classes,'cuts':cuts,'bins':[[dict(c) for c in row] for row in bins],'totals':dict(totals),'priors':priors,'power':w,'vix':use_vix,'label':k}
 return lambda s:prior(s) if not w else infer(s,w),prior,w,digest(state)
def score(k,a):
 n=len(a);b=[x for x in a if x['accepted']];pos=[x for x in a if x['eligible']];classes=CL[k];details={}
 for j,c in enumerate(classes):
  actual=sum(x['y']==j for x in a);calls=sum(x['accepted'] and x['pclass']==j for x in a);tp=sum(x['accepted'] and x['pclass']==j and x['y']==j for x in a);details[str(c)]={'actual':actual,'calls':calls,'true_positive':tp,'precision':tp/calls if calls else None,'recall':tp/actual if actual else None}
 return {'n':n,'accepted':len(b),'coverage':len(b)/n,'accepted_accuracy':sum(x['pclass']==x['y'] for x in b)/len(b) if b else None,'prior_accuracy_same_accepted':sum(x['baseclass']==x['y'] for x in b)/len(b) if b else None,'logloss':sum(x['loss'] for x in a)/n,'prior_logloss':sum(x['prior_loss'] for x in a)/n,'eligible_logloss':sum(x['loss'] for x in pos)/len(pos) if pos else None,'eligible_prior_logloss':sum(x['prior_loss'] for x in pos)/len(pos) if pos else None,'class_metrics':details,'release':'BLOCKED'}
def run(groups,use_vix):
 out={k:[] for k in KEYS};fits=[]
 for tr,ca,ev in splits(groups):
  assert max(s['matured'] for s in ca)<min(s['t'] for s in ev)
  for k in KEYS:
   pred,prior,w,h=fit(k,tr,ca,use_vix);p2,_,w2,h2=fit(k,tr,ca,use_vix);assert (w,h)==(w2,h2);fits.append([k,ev[0]['day'],w,h]);classes=CL[k]
   for s in ev:
    p=pred(s);b=prior(s);assert p==p2(s) and abs(sum(p)-1)<1e-9;y=classes.index(s['labels'][k]);a=max(range(len(p)),key=p.__getitem__);m=max(range(len(b)),key=b.__getitem__);eligible=k!='ML04' or s['eligible_reversal'];accepted=eligible and max(p)>=THRESHOLD and (k not in ('ML03','ML04') or a==1)
    out[k].append({'day':s['day'],'minute':s['i'],'y':y,'p':list(p),'prior':list(b),'pclass':a,'baseclass':m,'eligible':eligible,'accepted':accepted,'loss':cross(p,y),'prior_loss':cross(b,y)})
 return {'sessions':len(groups),'folds':len(fits)//4,'fit_hashes':fits,'summary':{k:score(k,a) for k,a in out.items()},'predictions':out}
if __name__=='__main__':
 t=time.monotonic();g,p,skip=collect();print(json.dumps({'scope':'expanded intraday historical development, reused dates; not independent holdout','points':POINTS,'horizon':H,'native_thresholds_unchanged':True,'index_only':run(g,False),'paired_index_control':run(p,False),'paired_index_vix':run(p,True),'skipped':skip,'data_sha256':digest(g),'seconds':time.monotonic()-t,'independent_holdout':False,'execution_authority':False,'promotion':False,'production_certified':False},sort_keys=True,allow_nan=False))
