import json,time,math,statistics as st,numpy as np
from probability import fit,joint,projections,CLASSES,nll
from intraday import collect,splits
from tiered import digest
from challenger import CL

def vector(s):
 p=s['prices'];r=[math.log(b/a) for a,b in zip(p,p[1:])];x=s['x'];sd=max(x[16],1e-8)
 return [max(-5,min(5,v/sd)) for v in r]+[math.log((x[1]+1e-8)/sd),math.log((x[6]+1e-8)/sd),x[12],x[13],x[17],x[18],s['i']/375]
def arrays(rows):return np.array([vector(s) for s in rows]),np.array([CLASSES.index(s['labels']['ML01']) for s in rows]),np.array([s['eligible_reversal'] for s in rows])
def run(groups):
 out={k:{a:[] for a in ('direct','joint','prior')} for k in CL};fits=[]
 for tr,ca,ev in splits(groups):
  assert max(s['matured'] for s in tr)+30<min(s['t'] for s in ca) and max(s['matured'] for s in ca)+30<min(s['t'] for s in ev)
  x,y,e=arrays(tr);c,v,f=arrays(ca);z,u,g=arrays(ev);mt=y!=1;mc=v!=1
  direct=fit(x,y,c,v,3);mag=fit(x[:,5:],mt.astype(int),c[:,5:],mc.astype(int),2);direction=fit(x[mt],(y[mt]==2).astype(int),c[mc],(v[mc]==2).astype(int),2)
  models=(direct,mag,direction);rep=(fit(x,y,c,v,3),fit(x[:,5:],mt.astype(int),c[:,5:],mc.astype(int),2),fit(x[mt],(y[mt]==2).astype(int),c[mc],(v[mc]==2).astype(int),2));assert models==rep
  # Common coherent training-only prior for every arm, including structural reversal eligibility.
  base=np.tile(direct.prior,(len(z),1));j=joint(mag.predict(z[:,5:])[:,1],direction.predict(z)[:,1]);arms={'direct':direct.predict(z),'joint':j,'prior':base};fits.append({'first_eval':ev[0]['day'],'lambdas':[a.lam for a in models],'state_sha256':digest([a.__dict__ for a in models])})
  for name,p in arms.items():
   for k,q in projections(p,g).items():
    for s,a in zip(ev,q):
     yy=CL[k].index(s['labels'][k]);assert a[yy]>0;out[k][name].append({'day':s['day'],'minute':s['i'],'y':yy,'p':a.tolist(),'loss':-math.log(a[yy]),'brier':float(sum((a-np.eye(len(a))[yy])**2))})
 def summ(a):return {'n':len(a),'logloss':st.mean(x['loss'] for x in a),'brier':st.mean(x['brier'] for x in a)}
 return {'folds':len(fits),'fits':fits,'summary':{k:{n:summ(a) for n,a in v.items()} for k,v in out.items()},'predictions':out}
if __name__=='__main__':
 t=time.monotonic();g,p,skip=collect();a=run(g);print(json.dumps({'scope':'historical development only, reused sessions; coherent classical residual candidate, not native fidelity replacement','sessions':len(g),'skipped':skip,'data_sha256':digest(g),'result':a,'seconds':time.monotonic()-t,'production_certified':False,'promotion':False,'execution_authority':False,'independent_holdout':False},sort_keys=True,allow_nan=False))
