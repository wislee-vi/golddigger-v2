"""Coherent probability research. Fixed prior, converged residuals, no execution authority."""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
GRID=(100.,10.,1.,.1); CLASSES=('down','range','up')

def matrix(x):
 a=np.asarray(x,dtype=float)
 if a.ndim!=2 or not len(a) or not a.shape[1] or not np.isfinite(a).all() or np.max(np.abs(a))>1e6:raise ValueError('invalid features')
 return a

def labels(y,k):
 a=np.asarray(y)
 if a.ndim!=1 or a.dtype.kind not in 'iu' or np.any(a<0) or np.any(a>=k):raise ValueError('invalid labels')
 return a

def nll(q,y):return float(np.mean(-np.log(np.maximum(q[np.arange(len(y)),y],1e-15))))
@dataclass(frozen=True)
class Fit:
 prior:tuple; mean:tuple; scale:tuple; weights:tuple; lam:float|None; trials:tuple
 def predict(self,x):
  a=matrix(x);m=np.array(self.mean);s=np.array(self.scale)
  if a.shape[1]!=len(m):raise ValueError('dimension mismatch')
  if self.lam is None:return np.tile(self.prior,(len(a),1))
  z=np.clip((a-m)/s,-5,5);z[:,s==1e30]=0;u=np.log(self.prior)+z@np.asarray(self.weights).T
  return np.exp(u-logsumexp(u,axis=1,keepdims=True))

def fit(x,y,c,v,k):
 x=matrix(x);c=matrix(c);y=labels(y,k);v=labels(v,k)
 if len(x)!=len(y) or len(c)!=len(v) or x.shape[1]!=c.shape[1]:raise ValueError('unaligned rows')
 p=(np.bincount(y,minlength=k)+1)/(len(y)+k);mu=x.mean(axis=0);sd=x.std(axis=0);sd[sd<1e-12]=1e30;z=np.clip((x-mu)/sd,-5,5);zc=np.clip((c-mu)/sd,-5,5);z[:,sd==1e30]=0;zc[:,sd==1e30]=0;d=x.shape[1];lp=np.log(p)
 w=np.zeros((k,d));best=nll(np.tile(p,(len(v),1)),v);chosen=None;trials=[(None,best,True)]
 def f(w,lam):
  w=w.reshape(k,d);u=lp+z@w.T;l=logsumexp(u,axis=1);q=np.exp(u-l[:,None]);q[np.arange(len(y)),y]-=1
  return float(np.mean(l-u[np.arange(len(y)),y])+.5*lam*np.sum(w*w)),(q.T@z/len(y)+lam*w).ravel()
 for lam in GRID:
  r=minimize(f,np.zeros(k*d),args=(lam,),jac=True,method='L-BFGS-B',options={'maxiter':300,'gtol':1e-8,'ftol':1e-12});val,g=f(r.x,lam);ok=bool(r.success and np.isfinite(r.x).all() and np.isfinite(val) and np.max(np.abs(g))<1e-5)
  u=lp+zc@r.x.reshape(k,d).T;loss=nll(np.exp(u-logsumexp(u,axis=1,keepdims=True)),v);trials.append((lam,loss,ok))
  if ok and loss<best-1e-12:w=r.x.reshape(k,d);best=loss;chosen=lam
 return Fit(tuple(p),tuple(mu),tuple(sd),tuple(map(tuple,w)),chosen,tuple(trials))

def joint(m,d):
 m=np.asarray(m);d=np.asarray(d)
 if m.shape!=d.shape or not np.isfinite(m).all() or not np.isfinite(d).all() or np.any((m<0)|(m>1)|(d<0)|(d>1)):raise ValueError('invalid probabilities')
 return np.column_stack((m*(1-d),1-m,m*d))

def projections(p,eligible):
 p=np.asarray(p);e=np.asarray(eligible,dtype=bool)
 if p.ndim!=2 or p.shape[1]!=3 or len(e)!=len(p) or not np.isfinite(p).all() or np.any(p<0) or not np.allclose(p.sum(axis=1),1,atol=1e-12):raise ValueError('invalid joint probabilities')
 down,r,up=p.T;rev=np.where(e,up,0.)
 return {'ML01':p,'ML02':np.column_stack((1-up,up)),'ML03':np.column_stack((1-down,down)),'ML04':np.column_stack((1-rev,rev))}
