"""Retrospective index experience only; no option labels or promotion."""
import hashlib,json,math
from datetime import datetime,timezone,timedelta
from collections import defaultdict,Counter
from pathlib import Path
IST=timezone(timedelta(hours=5,minutes=30))
HORIZONS=(5,15,30,60,120)
def experiences(rows):
    sessions=defaultdict(dict)
    for t,o,h,l,c in rows:
        dt=datetime.fromtimestamp(t,IST)
        if dt.second or not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h: raise ValueError('invalid candle')
        if t in sessions[dt.date()]: raise ValueError('duplicate candle')
        sessions[dt.date()][t]=c
    for day,bars in sorted(sessions.items()):
        start=int(datetime.combine(day,datetime.min.time(),IST).timestamp())+33300
        expected=[start+60*i for i in range(375)]
        if sorted(bars)!=expected: continue
        for i in range(5,375):
            t=expected[i]; c=bars[t]; feature=(c/bars[expected[i-5]]-1)
            for horizon in HORIZONS:
                if i+horizon>=375: continue
                end=expected[i+horizon]; ret=bars[end]/c-1
                yield {'session':str(day),'feature_asof':t+60,'label_maturity':end+60,'horizon':horizon,'past_return':feature,'future_return':ret,'direction':(ret>0)-(ret<0),'mode':'retrospective','point_in_time_verified':False}
def audit(path,expected_hash):
    raw=Path(path).read_bytes(); digest=hashlib.sha256(raw).hexdigest()
    if digest!=expected_hash: raise ValueError('source hash mismatch')
    rows=json.loads(raw)['rows']; counts=Counter(); sessions=set()
    for e in experiences(rows):
        # Existing 044 development window only; do not open prospective holdout.
        if e['session']>='2026-11-25': continue
        sessions.add(e['session']); counts[(e['horizon'],e['direction'])]+=1
    return {'source_sha256':digest,'sessions':len(sessions),'labels':sum(counts.values()),'by_horizon_direction':{f'{h}:{d}':n for (h,d),n in sorted(counts.items())},'mode':'retrospective','authenticated_labels':0,'independent_holdout':False,'model_promoted':False}
