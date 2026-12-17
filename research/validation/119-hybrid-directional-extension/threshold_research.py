import json, numpy as np
from direction import collect,mapping,splits
from probability import fit,projections,nll
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import matthews_corrcoef,balanced_accuracy_score,precision_score,recall_score

def run():
 g,_,_=collect(); out={k:[] for k in ('ML01','ML02','ML03','ML04')}; states=[]
 for tr,ca,ev in splits(g):
  assert max(s['matured'] for s in tr)<min(s['t'] for s in ca) and max(s['matured'] for s in ca)<min(s['t'] for s in ev)
  def arr(r):return np.array([s['context'] for s in r]),np.array([('down','range','up').index(s['labels']['ML01']) for s in r])
  x,y=arr(tr);c,v=arr(ca);e,u=arr(ev); prior=(np.bincount(y,minlength=3)+1)/(len(y)+3); mu=x.mean(0);sd=np.maximum(x.std(0),1e-8)
  a=fit(x,y,c,v,3);b=fit(mapping(x,mu,sd),y,mapping(c,mu,sd),v,3);t=HistGradientBoostingClassifier(max_iter=40,max_leaf_nodes=7,l2_regularization=5,random_state=42).fit(x,y)
  def p(z):return (a.predict(z)+b.predict(mapping(z,mu,sd))+t.predict_proba(z))/3
  ec=np.array([s['eligible_reversal'] for s in ca]);ee=np.array([s['eligible_reversal'] for s in ev]); pc=projections(p(c),ec);pe=projections(p(e),ee)
  for k in out:
   def target(z,elig):return z if k=='ML01' else (z==2).astype(int) if k=='ML02' else (z==0).astype(int) if k=='ML03' else ((z==2)&elig).astype(int)
   vc=target(v,ec);ue=target(u,ee)
   if k=='ML01':
    opts=[(a,1.,b) for a in (.5,1.,2.,3.) for b in (.5,1.,2.,3.)]; decide=lambda q,w:(q*np.array(w)).argmax(1); default=(1.,1.,1.)
   else:
    opts=list(np.linspace(.05,.65,25));decide=lambda q,w:(q[:,1]>=w).astype(int);default=.5
   best=max([default,*opts],key=lambda w:(matthews_corrcoef(vc,decide(pc[k],w)),w==default)); pred=decide(pe[k],best); base=decide(pe[k],default);states.append({'k':k,'day':ev[0]['day'],'threshold':best})
   out[k].extend(zip(ue.tolist(),pred.tolist(),base.tolist()))
 summary={}
 for k,r in out.items():
  y,p,b=np.array(r).T; avg='macro' if k=='ML01' else 'binary'
  def score(q):return {'mcc':matthews_corrcoef(y,q),'balanced_accuracy':balanced_accuracy_score(y,q),'precision':precision_score(y,q,average=avg,zero_division=0),'recall':recall_score(y,q,average=avg,zero_division=0)}
  summary[k]={'candidate':score(p),'default':score(b),'n':len(y)}
 return {'summary':summary,'states':states,'independent_holdout':False,'promotion':False,'execution_authority':False}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,allow_nan=False))
