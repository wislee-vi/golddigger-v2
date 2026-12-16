"""Native frozen shadow model integration; no strategy or order authority."""
from hashlib import sha256
from datetime import datetime
from neural_fabric import Event
from ml_shadow import REGISTRY, freeze

class NativeBridge:
    def __init__(self,journal):
        self.journal=journal
        self.engine=freeze({})  # No authenticated development labels.
    def evaluate(self,cycle_id,queries,occurred,received):
        if not isinstance(cycle_id,str) or not cycle_id or len(cycle_id)>100: raise ValueError('cycle identity')
        if set(queries)-set(REGISTRY): raise ValueError('unknown model')
        results=self.engine.evaluate(queries)
        for key,r in results.items():
            if r.model_id!=key or not r.shadow_only or r.source_sha256!=REGISTRY[key].sha256: raise ValueError('unexpected native result')
            # Preserve native clock without pretending it is the envelope clock.
            native=r.as_of.isoformat() if isinstance(r.as_of,datetime) else r.as_of
            event=Event(cycle_id+':'+key,'intelligence','ml_shadow',occurred,received,r.source_sha256,'retrospective',{'model_id':key,'native_as_of':native,'native_clock':REGISTRY[key].clock,'fit_sha256':r.fit_sha256,'reason':r.reason,'abstained':r.abstained,'shadow_only':True,'decision_authority':False})
            self.journal.append(event)
        return results
