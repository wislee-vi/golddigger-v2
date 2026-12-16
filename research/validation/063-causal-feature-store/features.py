"""Completed-bar features for retrospective research. No execution authority."""
import math,hashlib,json
from datetime import datetime,timezone,timedelta
from collections import defaultdict
IST=timezone(timedelta(hours=5,minutes=30)); WINDOWS=(1,3,5,15,30,60,120)
def features(rows,asof):
    if type(asof) is not int: raise ValueError('asof must be epoch seconds')
    groups=defaultdict(dict)
    for t,o,h,l,c in rows:
        if type(t) is not int or t%60 or not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h: raise ValueError('invalid bar')
        if t+60>asof: continue
        day=datetime.fromtimestamp(t,IST).date(); start=int(datetime.combine(day,datetime.min.time(),IST).timestamp())+33300
        if not start<=t<start+375*60: continue
        if t in groups[start]: raise ValueError('duplicate bar')
        groups[start][t]=(o,h,l,c)
    output={}
    for w in WINDOWS+(375,):
        complete=[]
        for start,items in sorted(groups.items()):
            for i in range(0,375-w+1,w):
                ts=start+i*60; end=ts+w*60
                if end>asof:break
                keys=range(ts,end,60)
                if not all(k in items for k in keys):continue
                bars=[items[k] for k in keys]
                complete.append({'start':ts,'end':end,'open':bars[0][0],'high':max(x[1] for x in bars),'low':min(x[2] for x in bars),'close':bars[-1][3]})
        output['daily' if w==375 else str(w)]=complete[-1] if complete else None
    return {'asof':asof,'bars':output,'mode':'retrospective','point_in_time_verified':False,'decision_authority':False}
def load(path,expected_sha256):
    from pathlib import Path
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError('source integrity')
    return json.loads(raw)['rows']
