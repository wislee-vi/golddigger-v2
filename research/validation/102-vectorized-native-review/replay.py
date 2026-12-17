import json,math,time,numpy as np
from models import Model,Row,CL,THRESHOLDS
from expanded import collect,folds
from tiered import digest
from sklearn.metrics import log_loss

def row(k,s):return Row(s['day'],s['t'],s['matured'],tuple(s['prices']),s['labels'][k])
def stats(k,a):
 n=len(a);b=[r for r in a if r['pred']!=-1];p=[r for r in a if r['p'] is not None];classes=CL[k];details={}
 for i,c in enumerate(classes):
  actual=sum(r['y']==i for r in a);calls=sum(r['pred']==i for r in a);tp=sum(r['pred']==i and r['y']==i for r in a);details[str(c)]={'actual':actual,'calls':calls,'true_positive':tp,'precision':tp/calls if calls else None,'recall':tp/actual if actual else None}
 loss=lambda key:float(np.mean([-math.log(max(r[key][r['y']],1e-15)) for r in p])) if p else None
 return {'n':n,'accepted':len(b),'correct':sum(r['pred']==r['y'] for r in b),'accuracy':sum(r['pred']==r['y'] for r in b)/len(b) if b else None,'coverage':len(b)/n,'training_majority_accuracy_same_rows':sum(r['majority']==r['y'] for r in b)/len(b) if b else None,'probability_rows':len(p),'logloss':loss('p'),'prior_logloss':loss('prior'),'class_metrics':details,'production_acceptance':'BLOCKED'}
def main():
 t=time.monotonic();rows,skip=collect();out={k:{'native':[],'classical':[]} for k in CL};fits=[]
 for tr,ca,ev in folds(rows):
  for k in CL:
   a,b,c=([row(k,s) for s in v] for v in (tr,ca,ev))
   for native in (True,False):
    m=Model(k,native).fit(a,b,c[0].t);m2=Model(k,native).fit(a,b,c[0].t);pred,p=m.predict(c);q,r=m2.predict(c);assert np.array_equal(pred,q) and np.allclose(p,r,rtol=0,atol=1e-12,equal_nan=True);name='native' if native else 'classical';fits.append({'key':k,'kind':name,'eval_first':c[0].day,'ready':m.ready,'reason':m.reason})
    out[k][name].extend({'day':s.day,'y':CL[k].index(s.label),'pred':int(y),'p':v.tolist() if np.isfinite(v).all() else None,'prior':m.prior.tolist(),'majority':m.majority} for s,y,v in zip(c,pred,p))
 return {'scope':'revised vectorized candidate; historical development folds reused','sessions':len(rows),'skipped':skip,'data_sha256':digest(rows),'diagnostic_thresholds':THRESHOLDS,'summary':{k:{n:stats(k,v) for n,v in a.items()} for k,a in out.items()},'predictions':out,'fits':fits,'seconds':time.monotonic()-t,'production_certified':False,'promotion':False,'execution_authority':False,'independent_holdout':False}
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,allow_nan=False))
