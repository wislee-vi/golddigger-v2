"""GD102 reviewed vectorized native successor, isolated retrospective research only."""
import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logsumexp
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from dataclasses import dataclass
from math import isfinite
MAX_TRAIN=128; MAX_BATCH=128; CUSUM_MIN=.5; THRESHOLDS={'ML01':.55,'ML02':.65,'ML03':.65,'ML04':.65}; CL={'ML01':('down','range','up'),'ML02':('no','yes'),'ML03':(0,1),'ML04':(0,1)}

def array(x,d):
 a=np.asarray(x)
 if a.dtype.kind not in 'iuf' or a.ndim!=2 or a.shape[1]!=d or len(a)==0 or not np.isfinite(a).all():raise ValueError('invalid matrix')
 return a.astype(np.float64)
def extract(closes,k):
 p=array(closes,6)
 if np.any(p<1e-8) or np.any(p>1e10):raise ValueError('invalid closes')
 r=p[:,1:]/p[:,:-1]-1
 if k in ('ML03','ML04'):
  if np.any(np.abs(r)>1):raise ValueError('return outside native domain')
  return r
 path=np.sum(np.abs(np.diff(p,axis=1)),axis=1);eff=np.divide(p[:,-1]-p[:,0],path,out=np.zeros(len(p)),where=path>0)
 return np.column_stack((p[:,-1]/p[:,0]-1,p[:,-1]/p[:,2]-1,eff,np.std(r,axis=1),p[:,-1]/np.max(p,axis=1)-1))
def cusum(z):
 z=array(z,5);c=np.zeros(len(z))
 for j in range(2,5):c=np.maximum(0,c+np.minimum(4,z[:,j])-.25)
 c[z[:,0]+z[:,1]>=0]=0
 return c/3

def kernel(a,b,k,native):
 a=array(a,5);b=array(b,5)
 if len(a)>MAX_BATCH or len(b)>MAX_TRAIN:raise ValueError('kernel budget')
 aa=.75*np.tanh(a) if k in ('ML01','ML02') else np.arctan(a);bb=.75*np.tanh(b) if k in ('ML01','ML02') else np.arctan(b)
 if native:
  q=np.ones((len(a),len(b)))
  for j in range(5):q*=np.cos(aa[:,j,None]-bb[None,:,j])**2
 elif k=='ML04':q=aa@bb.T
 else:
  q=np.zeros((len(a),len(b)))
  for j in range(5):q+=(aa[:,j,None]-bb[None,:,j])**2
  q=np.exp(-q)
 if k=='ML04':q+=cusum(a)[:,None]*cusum(b)[None,:]
 return q

@dataclass(frozen=True)
class Row:
 day:str; t:int; matured:int; prices:tuple; label:object

def validate_rows(rows,k):
 if not rows:raise ValueError('empty rows')
 prev=-1;days=set()
 for r in rows:
  if type(r.t) is not int or type(r.matured) is not int or not prev<r.t<r.matured or r.matured-r.t!=20 or r.day in days:raise ValueError('invalid chronology')
  if k in ('ML03','ML04') and type(r.label) is not int or r.label not in CL[k]:raise ValueError('invalid label')
  prev=r.t;days.add(r.day)
 return extract([r.prices for r in rows],k),np.array([CL[k].index(r.label) for r in rows],dtype=int)

class Platt:
 def fit(self,s,y):
  self.valid=False;s=np.asarray(s);y=np.asarray(y)
  if s.ndim!=1 or y.ndim!=1 or len(s)!=len(y) or len(y)<8 or set(y)!={0,1} or not np.isfinite(s).all():return self
  self.mean=float(s.mean());self.std=max(float(s.std()),1e-8);z=(s-self.mean)/self.std;p=np.clip(y.mean(),1e-6,1-1e-6)
  def fun(w):
   a,b=w;l=a*z+b;q=expit(l);e=q-y
   return float(np.mean(np.logaddexp(0,l)-y*l)+.005*a*a),np.array([np.mean(e*z)+.01*a,np.mean(e)])
  res=minimize(fun,[0.,np.log(p/(1-p))],jac=True,method='L-BFGS-B',bounds=[(0.,None),(None,None)],options={'maxiter':300,'gtol':1e-7,'ftol':1e-12});a,b=res.x;loss,g=fun(res.x);projected=max(abs(g[1]),abs(g[0]) if a>1e-8 else max(0.,-g[0]));self.valid=bool(res.success and np.isfinite(res.x).all() and np.isfinite(loss) and projected<=1e-5 and a>1e-6);self.a=float(a);self.b=float(b);return self
 def predict(self,s):
  s=np.asarray(s);return expit(self.a*(s-self.mean)/self.std+self.b) if self.valid else np.full(len(s),np.nan)

class Model:
 def __init__(self,k,native):
  if k not in CL or type(native) is not bool:raise ValueError('unknown model')
  self.k=k;self.native=native;self.ready=False;self.prior=None;self.reason='unfitted';self.temp=1.;self.last=-1
 def scale(self,x):return (x-self.mean)/self.std
 def logits(self,z):
  if self.native:
   s=kernel(z,self.z,self.k,True);q=np.column_stack([s[:,self.y==i].mean(axis=1) for i in range(3)]);return np.log(np.maximum(q,1e-15))+np.log(self.prior)
  return self.lr.decision_function(.75*np.tanh(z))
 def raw(self,z):return self.svc.decision_function(kernel(z,self.z,self.k,self.native))
 def fit(self,tr,ca,eval_start):
  self.ready=False;self.reason='insufficient_classes';x,y=validate_rows(tr,self.k);a,b=validate_rows(ca,self.k)
  if len(tr)>MAX_TRAIN or len(ca)>MAX_BATCH or not max(r.matured for r in tr)+30<ca[0].t or not max(r.matured for r in ca)+30<eval_start or {r.day for r in tr}&{r.day for r in ca}:raise ValueError('budget or embargo violation')
  self.last=eval_start;nc=len(CL[self.k]);self.prior=(np.bincount(y,minlength=nc)+1)/(len(y)+nc);self.majority=int(np.argmax(self.prior))
  if any(np.sum(y==j)<3 or np.sum(b==j)<2 for j in range(nc)):return self
  self.mean=x.mean(axis=0);self.std=np.maximum(x.std(axis=0),1e-4 if self.k in ('ML03','ML04') else 1e-10);self.z=self.scale(x);self.y=y;z=self.scale(a)
  if self.k=='ML01':
   if not self.native:
    self.lr=LogisticRegression(C=1.,max_iter=1000,solver='lbfgs',tol=1e-7);self.lr.fit(.75*np.tanh(self.z),y)
    if np.any(self.lr.n_iter_>=1000):self.reason='solver_limit';return self
   l=self.logits(z)
   def loss(t):
    u=l/t;return float(np.mean(logsumexp(u,axis=1)-u[np.arange(len(b)),b]))
   res=minimize_scalar(loss,bounds=(.1,10.),method='bounded',options={'xatol':1e-6});self.temp=float(res.x);self.ready=bool(res.success and np.isfinite(res.fun))
  else:
   self.svc=SVC(kernel='precomputed',C=1.,class_weight='balanced',tol=1e-4,max_iter=100000);self.svc.fit(kernel(self.z,self.z,self.k,self.native),y)
   if self.svc.fit_status_!=0:self.reason='solver_limit';return self
   self.cal=Platt().fit(self.raw(z),b);self.ready=self.cal.valid
  self.reason='ok' if self.ready else 'invalid_calibration';return self
 def predict(self,rows):
  if any(r.t<self.last for r in rows):raise ValueError('prediction before readiness')
  x=extract([r.prices for r in rows],self.k);nc=len(CL[self.k]);p=np.full((len(rows),nc),np.nan);out=np.full(len(rows),-1,dtype=int)
  if not self.ready:return out,p
  for i in range(0,len(x),MAX_BATCH):
   z=self.scale(x[i:i+MAX_BATCH]);
   if self.k=='ML01':l=self.logits(z)/self.temp;q=np.exp(l-logsumexp(l,axis=1,keepdims=True))
   else:v=self.cal.predict(self.raw(z));q=np.column_stack((1-v,v))
   a=np.argmax(q,axis=1);ok=np.isfinite(q).all(axis=1)&(q.max(axis=1)>=THRESHOLDS[self.k])
   if self.k in ('ML03','ML04'):ok&=a==1
   if self.k=='ML04':ok&=cusum(z)>=CUSUM_MIN
   p[i:i+len(z)]=q;out[i:i+len(z)]=np.where(ok,a,-1)
  return out,p
