"""Versioned, completed-bar retrospective features. No prediction or order authority."""
from collections import deque,namedtuple
from bisect import bisect_right
from types import MappingProxyType
import math,statistics,threading
from fast_cache import FastCache
from regimes import select
VERSION='081-session-local-v1'
Feature=namedtuple('Feature','end close sma20 ema12 ema26 macd rsi14 atr14 roc5 realized_vol20 pattern5')
def compute(rows):
    closes=deque(maxlen=20); returns=deque(maxlen=20); trs=deque(maxlen=14); gains=deque(maxlen=14); losses=deque(maxlen=14); prev=None; e12=e26=None; result=[]
    for t,end,o,h,l,c in rows:
        e12=c if e12 is None else e12+(c-e12)*2/13; e26=c if e26 is None else e26+(c-e26)*2/27
        if prev is not None:
            delta=c-prev; gains.append(max(delta,0)); losses.append(max(-delta,0)); returns.append(math.log(c/prev))
        trs.append(h-l if prev is None else max(h-l,abs(h-prev),abs(l-prev))); closes.append(c)
        g=sum(gains); loss=sum(losses); rsi=None if len(gains)<14 else (50.0 if g==loss==0 else 100.0 if loss==0 else 100-100/(1+g/loss))
        result.append(Feature(end,c,statistics.mean(closes) if len(closes)==20 else None,e12,e26,e12-e26,rsi,statistics.mean(trs) if len(trs)==14 else None,c/closes[-6]-1 if len(closes)>=6 else None,statistics.stdev(returns) if len(returns)==20 else None,tuple(returns)[-5:] if len(returns)>=5 else None));prev=c
    return tuple(result)
class SharedFeatures:
    def __init__(self,cache=None):
        self.cache=cache if cache is not None else FastCache();self.lock=threading.Lock();self.state=('',MappingProxyType({}),MappingProxyType({}))
    def refresh(self):
        with self.lock:
            info=self.cache.refresh(); snap=self.cache.snapshot; old,groups,routes=self.state
            if old==snap.manifest_hash:return dict(info,feature_groups_added=0)
            new=dict(groups); nr=dict(routes); count=0
            for key,(ends,rows) in snap.groups.items():
                if key in new:continue
                new[key]=(ends,compute(rows));count+=1
                if key[2]==1:
                    closes=[r[-1] for r in rows];nr[key[:2]]=tuple(tuple(select(closes[max(0,i-60):i+1])['regimes']) for i in range(len(closes)))
            self.state=(snap.manifest_hash,MappingProxyType(new),MappingProxyType(nr));return dict(info,feature_groups_added=count)
    def query(self,series,day,window,asof):
        version,groups,routes=self.state;ends,rows=groups[(series,day,window)];i=bisect_right(ends,asof)
        return None if i==0 else rows[i-1]
    def context(self,series,day,asof):
        version,groups,routes=self.state;frames={}
        for w in (1,3,5,15,30,60,120,375):
            ends,rows=groups[(series,day,w)];i=bisect_right(ends,asof);frames[str(w)]=None if i==0 else rows[i-1]._asdict()
        ends,_=groups[(series,day,1)];i=bisect_right(ends,asof)
        return {'version':VERSION,'source_manifest_sha256':version,'asof':asof,'series':series,'session':day,'frames':frames,'regimes':routes[(series,day)][i-1] if i else ('uncertain',),'mode':'retrospective','point_in_time_verified':False,'decision_authority':False}
