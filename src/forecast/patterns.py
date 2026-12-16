"""Exploratory chronological index pattern benchmark, not a certified model."""
from collections import Counter,defaultdict
import math,json,hashlib
from pathlib import Path
from experience import experiences

def bucket(r):
    return sum(r>=x for x in (-.002,-.0005,0,.0005,.002))
def evaluate(records):
    days=sorted({e['session'] for e in records}); split=int(len(days)*.7)
    if split<1 or split>=len(days): raise ValueError('insufficient sessions')
    train=set(days[:split]); test=set(days[split:]); counts=defaultdict(Counter); base=defaultdict(Counter)
    for e in records:
        if e['session'] in train:
            counts[e['horizon'],bucket(e['past_return'])][e['direction']]+=1; base[e['horizon']][e['direction']]+=1
    metrics=defaultdict(lambda: [0,0,0,0.,0.])
    for e in records:
        if e['session'] not in test: continue
        h=e['horizon']; c=counts[h,bucket(e['past_return'])]; b=base[h]; y=e['direction']; p=[(c[k]+1)/(sum(c.values())+3) for k in (-1,0,1)]; q=[(b[k]+1)/(sum(b.values())+3) for k in (-1,0,1)]; m=metrics[h]; m[0]+=1; m[1]+=(-1,0,1)[p.index(max(p))]==y; m[2]+=(-1,0,1)[q.index(max(q))]==y; m[3]-=math.log(p[y+1]); m[4]-=math.log(q[y+1])
    return {'train_sessions':len(train),'evaluation_sessions':len(test),'split_date':days[split],'independent_holdout':False,'metrics':{h:{'n':n,'pattern_accuracy':a/n,'baseline_accuracy':b/n,'pattern_logloss':l/n,'baseline_logloss':q/n} for h,(n,a,b,l,q) in metrics.items()},'pattern_counts':{f'{h}:{k}':dict(v) for (h,k),v in counts.items()},'promoted':False}
