"""L1 underlying-only research predictions. No native model replacement or trade authority."""
import math, statistics, hashlib, json
from datetime import datetime, timezone
from dataclasses import dataclass
from predictive_validation import study as s
from causal_shadow import context, stamp
from neural_fabric import Event

CLASSES=('up','down','range')
CUTOFF='2026-11-25'
HORIZONS=(5,15,30,60,120)
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def archived_days():
    meta=s.read('manifest',s.MANIFEST)
    a=s.sessions('nifty',meta['nifty']); b=s.sessions('vix',meta['vix'])
    if a.keys()!=b.keys() or any(a[k].keys()!=b[k].keys() for k in a):raise ValueError('unaligned archive')
    return {k:v for k,v in a.items() if list(v)==list(range(375))}

def feature(day,i):
    start=max(0,i-60)
    if i<5 or not all(k in day for k in range(start,i+1)):return None
    r=[day[k]/day[k-1]-1 for k in range(start+1,i+1)]
    sigma=statistics.pstdev(r[-5:]); scale=statistics.pstdev(r)
    return (math.log((sigma+1e-5)/(scale+1e-5)),math.log1p(scale*10000),sum(r[-5:])/(scale+1e-5),i/375)

def examples(days,dates,h,task):
    out=[]
    for date in dates:
        day=days[date]
        for i in range(5,375-h,h):
            x=feature(day,i)
            if x is None or not all(k in day for k in range(i,i+h+1)):continue
            sigma=statistics.pstdev(day[k]/day[k-1]-1 for k in range(i-4,i+1))
            delta=day[i+h]/day[i]-1; band=sigma*math.sqrt(h)
            y=0 if delta>band else 1 if delta<-band else 2
            if task=='reversal':
                past=day[i]/day[i-5]-1
                if abs(past)<=sigma*math.sqrt(5):continue
                y=int((past>0 and y==1) or (past<0 and y==0))
            out.append((date,i,x,y))
    return out

@dataclass(frozen=True)
class Frozen:
    task:str
    horizon:int
    transform:object
    models:tuple
    temperatures:tuple
    training_dates:tuple
    calibration_dates:tuple
    evaluation_dates:tuple
    fit_sha256:str
    def predict(self,date,x):
        if date not in self.evaluation_dates or date>=CUTOFF or x is None:raise ValueError('outside development evaluation')
        return {name:s.soften(model(self.transform(x)),t) for (name,model),t in zip(self.models,self.temperatures)}

def fit(days,h,task='direction',train_count=34,cal_count=8):
    if h not in HORIZONS or task not in ('direction','reversal'):raise ValueError('task')
    dates=tuple(sorted(days))
    if any(d>=CUTOFF for d in dates) or len(dates)<train_count+cal_count+4:raise ValueError('partition')
    tr=dates[:train_count]; ca=dates[train_count+1:train_count+1+cal_count]; ev=dates[train_count+cal_count+2:]
    a=examples(days,tr,h,task); b=examples(days,ca,h,task)
    if len(a)<30 or len(b)<10 or len({r[3] for r in a})<(3 if task=='direction' else 2):raise ValueError('insufficient support')
    raw=[(x,y) for _,_,x,y in a]; trans=s.standardize(raw)
    train=[(trans(x),y) for x,y in raw]; cal=[(trans(x),y) for _,_,x,y in b]
    # Fixed hyperparameters; calibration never uses evaluation outcomes.
    # Reversal is encoded as a binary label with a third unused class;
    # normalize its first two scores explicitly before calibration.
    def binary(model):
        def predict(x):
            p=model(x); return (p[0]/(p[0]+p[1]),p[1]/(p[0]+p[1]))
        return predict
    models=(('classical',s.logistic(train,.1)),('fidelity',s.challenger(train,.8)))
    if task=='reversal':models=tuple((n,binary(m)) for n,m in models)
    temps=tuple(s.calibrate(m,cal) for _,m in models)
    return Frozen(task,h,trans,models,temps,tr,ca,ev,digest([task,h,a,b,temps,'v1']))

def summary(model,days):
    data=examples(days,model.evaluation_dates,model.horizon,model.task)
    counts={}
    for date,i,x,y in data:
        for name,p in model.predict(date,x).items():
            z=counts.setdefault(name,{'n':0,'correct':0,'loss':0.,'brier':0.,'accepted':0,'directional':0})
            k=max(range(len(p)),key=lambda k:p[k])
            z['n']+=1;z['correct']+=int(k==y);z['loss']-=math.log(max(p[y],1e-15))
            z['brier']+=sum((v-(i==y))**2 for i,v in enumerate(p))
            z['accepted']+=int(max(p)>=.6)
            if model.task=='direction':z['directional']+=int(k!=2 and max(p)>=.6)
    for z in counts.values():
        for k in ('loss','brier'):z[k]/=z['n']
    return counts

def prediction_event(model, date, minute, prefix, received, cycle):
    # Only complete current-day input through the decision minute.
    if not 5<=minute<375 or set(prefix)!=set(range(minute+1)):
        raise ValueError('incomplete causal prefix')
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in prefix.values()):raise ValueError('price')
    asof=int(datetime.fromisoformat(date+'T09:15:00+05:30').timestamp())+(minute+1)*60
    if type(received) is not int or received<asof:raise ValueError('receipt')
    p=model.predict(date,feature(prefix,minute))
    payload={'tier':'L1','task':model.task,'horizon':model.horizon,'classes':list(CLASSES if model.task=='direction' else ('no_reversal','reversal')),'probabilities':p,
             'fit_sha256':model.fit_sha256,'prefix_sha256':digest(sorted(prefix.items())),
             'authenticated_labels':False,'decision_authority':False,'shadow_only':True,
             'proxy_for': ['ML01','ML02','ML03','ML11'] if model.task=='direction' else ['ML04','ML11'],
             'abstentions':{k:max(v)<.6 for k,v in p.items()}}
    return Event(cycle,'intelligence','L1_proxy',stamp(asof),datetime.fromtimestamp(received,timezone.utc).isoformat(),model.fit_sha256,'retrospective',payload)
