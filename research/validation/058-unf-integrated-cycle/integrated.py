from datetime import datetime
from neural_fabric import Event
from ml_shadow import REGISTRY,freeze
from cycles import commit_cycle
class IntegratedShadow:
    def __init__(self,journal): self.journal=journal; self.engine=freeze({})
    def evaluate(self,cycle_id,queries,occurred,received,mode):
        if mode not in ('synthetic','retrospective','observed'): raise ValueError('mode')
        if set(queries)-set(REGISTRY): raise ValueError('unknown model')
        results=self.engine.evaluate(queries); events=[]
        for k,r in results.items():
            if r.model_id!=k or not r.shadow_only or r.source_sha256!=REGISTRY[k].sha256: raise ValueError('native lineage')
            native=r.as_of.isoformat() if isinstance(r.as_of,datetime) else r.as_of
            events.append(Event(cycle_id+':'+k,'intelligence','ml_shadow',occurred,received,r.source_sha256,mode,{'model_id':k,'native_as_of':native,'native_clock':REGISTRY[k].clock,'fit_sha256':r.fit_sha256,'reason':r.reason,'abstained':r.abstained,'shadow_only':True,'decision_authority':False}))
        commit_cycle(self.journal,cycle_id,events)
        return results
