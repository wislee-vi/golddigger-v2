"""Retrospective provisional-contract continuity inventory, never quote authentication."""
import json,hashlib,collections
from datetime import datetime,timezone,timedelta
from pathlib import Path
IST=timezone(timedelta(hours=5,minutes=30))
def inventory(rows):
    groups=collections.defaultdict(set)
    for day,t,expiry,strike,side,lot,*prices in rows:
        dt=datetime.fromtimestamp(t,IST)
        if dt.date().isoformat()!=day or t%60 or not 555<=dt.hour*60+dt.minute<930:raise ValueError('bar clock')
        key=(day,expiry,strike,side,lot)
        if t in groups[key]:raise ValueError('duplicate')
        groups[key].add(t)
    gaps=[]; checks=0
    for key,ts in sorted(groups.items()):
        for t in range(min(ts),max(ts),60):
            checks+=1
            if t+60 not in ts:gaps.append({'session':key[0],'provisional_expiry':key[1],'strike':key[2],'side':key[3],'lot':key[4],'missing_bar_start':t+60})
    return {'keys':len(groups),'interior_minute_checks':checks,'missing_interior_bars':len(gaps),'gaps':gaps,'mode':'retrospective','authenticated_quotes':0,'exact_identity_verified':False}
def audit(path,expected):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('source hash')
    return inventory(json.loads(raw)['rows'])
