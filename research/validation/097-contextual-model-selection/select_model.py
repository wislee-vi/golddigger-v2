"""Development-only context-conditioned probability estimation; no native promotion."""
import math,statistics as st,sqlite3,json,time
from datetime import datetime
from challenger import collect,CL,THRESHOLD,summary,cross
from expanded import folds,KEYS,END
from train import DB,I
from tiered import digest

def contextual(s):
 x=s['x'];return [math.log((x[1]+1e-8)/(x[16]+1e-8)),x[2],x[7],x[12],x[17]]
def paired(rows):
 out=[]
 with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
  ds={r[0] for r in c.execute("select session from coverage where series='vix' and regular_count=375 and session<?",(END,))}
  for s in rows:
   d=s['day']
   if d not in ds:continue
   start=int(datetime.fromisoformat(d+'T09:15:00+05:30').timestamp());p=c.execute("select end,c from index_bars where series='vix' and session=? and window=1 and end<=? order by end",(d,start+(I+1)*60)).fetchall()
   if len(p)!=I+1 or any(t!=start+(i+1)*60 or not math.isfinite(v) or v<=0 for i,(t,v) in enumerate(p)):continue
   z=[v for _,v in p];out.append(dict(s,vix=[math.log(z[-1]),math.log(z[-1]/z[-6]),math.log(z[-1]/z[0])]))
 return out

def probabilities(labels,classes,prior=None,strength=0):
 p=prior if prior is not None else [1/len(classes)]*len(classes);den=len(labels)+strength
 if den<=0:raise ValueError('empty probability estimate')
 return [(sum(y==c for y in labels)+strength*q)/den for c,q in zip(classes,p)]
def structural(k,s):return k=='ML04' and s['prices'][-1]>=s['prices'][0]
def eligible(k,s):return not structural(k,s)
def fit(k,tr,ca,use_vix=False):
 if not max(s['matured'] for s in tr)<min(s['t'] for s in ca):raise ValueError('overlapping training labels')
 classes=CL[k];pool=[s for s in tr if eligible(k,s)];prior=probabilities([s['labels'][k] for s in tr],classes,strength=len(classes));conditional=probabilities([s['labels'][k] for s in pool],classes,strength=len(classes));z=[0.999999,0.000001]
 def base(s):return z if structural(k,s) else conditional
 def vec(s):return contextual(s)+(s['vix'] if use_vix else [])
 if not pool:return 'conditional_prior',base,prior,base,digest([k,prior,conditional])
 cols=list(zip(*(vec(s) for s in pool)));scale=[(st.mean(c),max(st.pstdev(c),1e-6)) for c in cols]
 def norm(s):return [max(-4,min(4,(v-m)/sd)) for v,(m,sd) in zip(vec(s),scale)]
 ref=[(norm(s),s['labels'][k]) for s in pool]
 def knn(s,n):
  if structural(k,s):return z
  x=norm(s);near=sorted(enumerate(ref),key=lambda a:(sum((u-v)**2 for u,v in zip(x,a[1][0])),a[0]))[:n]
  return probabilities([r[1][1] for r in near],classes,conditional,8)
 choices={'conditional_prior':base,**{f'knn{n}':(lambda s,n=n:knn(s,n)) for n in (15,30,60)}}
 loss={name:sum(cross(f(s),classes.index(s['labels'][k])) for s in ca) for name,f in choices.items()};name=min(choices,key=lambda n:(loss[n],n!='conditional_prior',n));return name,choices[name],prior,base,digest([k,use_vix,name,scale,ref,prior,conditional])

def run(rows,use_vix):
 out={k:[] for k in KEYS};fits=[]
 for tr,ca,ev in folds(rows):
  if max(s['matured'] for s in ca)>=min(s['t'] for s in ev):raise ValueError('evaluation overlap')
  for k in KEYS:
   name,pred,prior,base,h=fit(k,tr,ca,use_vix);n2,p2,_,_,h2=fit(k,tr,ca,use_vix);assert name==n2 and h==h2;fits.append({'model':k,'first_evaluation':ev[0]['day'],'selected':name,'sha256':h});classes=CL[k]
   for s in ev:
    p=pred(s);assert p==p2(s) and abs(sum(p)-1)<1e-9;y=classes.index(s['labels'][k]);b=base(s);a=max(range(len(p)),key=p.__getitem__);maj=max(range(len(prior)),key=prior.__getitem__);accepted=max(p)>=THRESHOLD and (k not in ('ML03','ML04') or a==1)
    out[k].append({'day':s['day'],'pred':a,'y':y,'p':p,'prior':prior,'conditional_prior':b,'accepted':accepted,'majority':maj,'loss':cross(p,y),'prior_loss':cross(prior,y),'conditional_loss':cross(b,y),'brier':sum((v-(j==y))**2 for j,v in enumerate(p)),'prior_brier':sum((v-(j==y))**2 for j,v in enumerate(prior)),'eligible':eligible(k,s)})
 result={}
 for k,a in out.items():
  b=[x for x in a if x['eligible']];s=summary(a);s['conditional_prior_logloss']=sum(x['conditional_loss'] for x in a)/len(a);s['eligible_samples']=len(b);s['eligible_logloss']=sum(x['loss'] for x in b)/len(b) if b else None;s['eligible_conditional_prior_logloss']=sum(x['conditional_loss'] for x in b)/len(b) if b else None;s['selection_counts']={n:sum(f['model']==k and f['selected']==n for f in fits) for n in ('conditional_prior','knn15','knn30','knn60')};result[k]=s
 return {'sessions':len(rows),'data_sha256':digest(rows),'summary':result,'fits':fits,'predictions':out,'independent_holdout':False}
if __name__=='__main__':
 t=time.monotonic();rows,skip=collect();p=paired(rows);print(json.dumps({'scope':'retrospective development; reused evaluated historical data; no forward claim','index_only':run(rows,False),'paired_vix':run(p,True),'candidate_selection':'calibration logloss only, conditional prior fallback, fixed 15/30/60 neighbor alternatives','native_thresholds_unchanged':True,'seconds':time.monotonic()-t,'execution_authority':False,'promotion':False,'production_certified':False},sort_keys=True,allow_nan=False))
