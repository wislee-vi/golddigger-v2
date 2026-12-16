"""Read-only retrospective/synthetic shadow cycle. No trading authority."""
from datetime import datetime, timezone
from hashlib import sha256
import json, math
from pathlib import Path
from features import features, IST, load
from regimes import select
from ml_shadow import REGISTRY, freeze
from neural_fabric import Event
from cycles import commit_cycle

ARCHIVE = Path('/srv/gdv2-research/inputs/observed-index/nifty.json')
ARCHIVE_SHA = 'bb3ffdc0e4dd7e21f5aa12a5cc38c35858117cdb5c48ca2dc9c6893c5334acb9'

def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def stamp(t):
    if type(t) is not int or t < 0 or t%60:
        raise ValueError('minute boundary required')
    return datetime.fromtimestamp(t,timezone.utc).isoformat()

def context(rows,asof):
    stamp(asof)
    local=datetime.fromtimestamp(asof,IST)
    start=int(local.replace(hour=9,minute=15,second=0,microsecond=0).timestamp())
    if not start+60<=asof<=start+375*60:
        raise ValueError('outside regular-session boundary')
    if len(rows)>40000: raise ValueError('bounded archive')
    visible={}
    for row in rows:
        if len(row)!=5 or type(row[0]) is not int: raise ValueError('row shape')
        t=row[0]
        if not start<=t<asof: continue
        if t%60 or t in visible: raise ValueError('duplicate or off-minute bar')
        if any(type(v) not in (float,int) or not math.isfinite(v) or v<=0 for v in row[1:]):
            raise ValueError('invalid price')
        if not row[3]<=min(row[1],row[4])<=max(row[1],row[4])<=row[2]:
            raise ValueError('invalid OHLC')
        visible[t]=tuple(row)
    ordered=[visible[t] for t in sorted(visible)]
    missing=[t for t in range(start,asof,60) if t not in visible]
    trailing=list(range(asof-61*60,asof,60))
    contiguous=not missing and trailing[0]>=start and all(t in visible for t in trailing)
    frames=features(ordered,asof)['bars']
    routing=select([visible[t][4] for t in trailing] if contiguous else ())
    return {'asof':asof,'prefix_sha256':digest(ordered),'closed_bars':len(ordered),
            'missing_minutes':len(missing),'contiguous_61':contiguous,'bars':frames,
            'routing':routing,'point_in_time_verified':False,'decision_authority':False}

class CausalShadow:
    def __init__(self,journal):
        self.journal=journal
        self.engine=freeze({})

    def synthetic(self,cycle_id,rows,asof,received):
        return self._run(cycle_id,rows,asof,received,'synthetic',None)

    def retrospective(self,cycle_id,asof,received):
        # The archive is immutable and pinned; original publication vintages are not known.
        return self._run(cycle_id,load(ARCHIVE,ARCHIVE_SHA),asof,received,'retrospective',ARCHIVE_SHA)

    def _run(self,cycle_id,rows,asof,received,mode,source):
        if not isinstance(cycle_id,str) or not cycle_id or len(cycle_id)>100:
            raise ValueError('cycle identity')
        occurred=stamp(asof)
        if type(received) is not int or received<asof:
            raise ValueError('receipt before decision')
        receipt=datetime.fromtimestamp(received,timezone.utc).isoformat()
        ctx=context(rows,asof)
        ctx['archive_sha256']=source
        ctx['mode']=mode
        # No authenticated training labels or eligible exact-contract inputs:
        # abstain instead of converting technical features to invented model queries.
        results=self.engine.evaluate({})
        events=[]
        for key,r in results.items():
            if r.model_id!=key or not r.shadow_only or not r.abstained or r.source_sha256!=REGISTRY[key].sha256:
                raise ValueError('unexpected native result')
            payload={'model_id':key,'native_as_of':None,'native_clock':REGISTRY[key].clock,
                     'fit_sha256':r.fit_sha256,'reason':r.reason,'abstained':True,
                     'shadow_only':True,'decision_authority':False,'context':ctx}
            events.append(Event(cycle_id+':'+key,'intelligence','ml_shadow',occurred,receipt,r.source_sha256,mode,payload))
        committed=commit_cycle(self.journal,cycle_id,events)
        return {'context':ctx,'native_count':len(results),'abstentions':len(results),
                'committed':committed,'shadow_only':True,'decision_authority':False}
