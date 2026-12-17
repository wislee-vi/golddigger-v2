import json, numpy as np
from collections import Counter
from direction import collect, mapping, splits
from probability import fit, projections, nll
from sklearn.ensemble import HistGradientBoostingClassifier
from tiered import digest

def run():
 g,_,_=collect(); results={k:[] for k in ('ML01','ML02','ML03','ML04')}; choices=[]
 for tr,ca,ev in splits(g):
  assert max(s['matured'] for s in tr)<min(s['t'] for s in ca) and max(s['matured'] for s in ca)<min(s['t'] for s in ev)
  def arr(rows):return np.array([s['context'] for s in rows]),np.array([('down','range','up').index(s['labels']['ML01']) for s in rows])
  x,y=arr(tr);c,v=arr(ca);e,u=arr(ev); prior=(np.bincount(y,minlength=3)+1)/(len(y)+3)
  mu=x.mean(0);sd=np.maximum(x.std(0),1e-8)
  a=fit(x,y,c,v,3); b=fit(mapping(x,mu,sd),y,mapping(c,mu,sd),v,3)
  tree=HistGradientBoostingClassifier(max_iter=40,max_leaf_nodes=7,l2_regularization=5,random_state=42).fit(x,y)
  assert list(tree.classes_)==[0,1,2]
  def candidates(z):
   p=a.predict(z);q=b.predict(mapping(z,mu,sd));t=tree.predict_proba(z)
   return {'prior':np.tile(prior,(len(z),1)),'classical':p,'quantum_mapped':q,'boosting':t,'hybrid':(p+q+t)/3}
  cal=candidates(c);name=min(cal,key=lambda k:(nll(cal[k],v),k!='prior',k));choices.append(name)
  pred=candidates(e);eligible=[s['eligible_reversal'] for s in ev];p=projections(pred[name],eligible);base=projections(pred['prior'],eligible)
  for k in results:
   target=u if k=='ML01' else (u==2).astype(int) if k=='ML02' else (u==0).astype(int) if k=='ML03' else ((u==2)&eligible).astype(int)
   for i,s in enumerate(ev):
    assert np.isclose(p[k][i].sum(),1)
    results[k].append({'day':s['day'],'y':int(target[i]),'p':p[k][i].tolist(),'baseline':base[k][i].tolist()})
 summary={}
 for k,r in results.items():
  y=np.array([s['y'] for s in r]);p=np.array([s['p'] for s in r]);b=np.array([s['baseline'] for s in r]);summary[k]={'n':len(y),'logloss':nll(p,y),'baseline_logloss':nll(b,y),'accuracy':float(np.mean(p.argmax(1)==y)),'baseline_accuracy':float(np.mean(b.argmax(1)==y))}
 return {'summary':summary,'selection':dict(Counter(choices)),'predictions':results,'scope':'reused retrospective development only','independent_holdout':False,'promotion':False,'execution_authority':False}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,allow_nan=False))
