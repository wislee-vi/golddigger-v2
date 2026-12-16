from regimes import select
from integrated import IntegratedShadow
class ShadowPipeline:
    def __init__(self,journal): self.native=IntegratedShadow(journal)
    def evaluate(self,cycle_id,closes,queries,occurred,received,mode):
        routing=select(closes)
        results=self.native.evaluate(cycle_id,queries,occurred,received,mode)
        return {'routing':routing,'native_count':len(results),'abstentions':sum(r.abstained for r in results.values()),'decision_authority':False,'shadow_only':True}
