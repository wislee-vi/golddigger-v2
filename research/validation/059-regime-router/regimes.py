"""Exploratory regime routing; no trade or model promotion authority."""
import math,statistics
EXPERTS={'trending':('momentum','directional'),'sideways':('mean_reversion','regime'),'high_volatility':('volatility','scenario'),'breakout':('pattern','entry'),'reversal':('reversal','handover'),'uncertain':('confidence','abstention')}
def route(closes):
    x=tuple(closes)
    if len(x)<61 or any(not math.isfinite(v) or v<=0 for v in x): return ('uncertain',)
    x=x[-61:]; r=[math.log(b/a) for a,b in zip(x,x[1:])]; recent=r[-20:]; prior=r[:-20]; s=statistics.stdev(prior); v=statistics.stdev(recent); move=sum(recent); travel=sum(abs(z) for z in recent); efficiency=abs(move)/travel if travel else 0; tags=[]
    if s<=0 or travel<=0: return ('uncertain',)
    if efficiency>=.55 and abs(move)>=2*s*math.sqrt(20): tags.append('trending')
    if efficiency<=.25 and v<=1.5*s: tags.append('sideways')
    if v>=1.8*s: tags.append('high_volatility')
    if (x[-1]>max(x[-21:-1]) or x[-1]<min(x[-21:-1])) and abs(r[-1])>=2*s: tags.append('breakout')
    a=sum(r[-20:-5]); b=sum(r[-5:]);
    if a*b<0 and abs(a)>=2*s*math.sqrt(15) and abs(b)>=2*s*math.sqrt(5): tags.append('reversal')
    return tuple(tags) or ('uncertain',)
def select(closes):
    tags=route(closes); return {'regimes':tags,'experts':tuple(dict.fromkeys(e for t in tags for e in EXPERTS[t])),'shadow_only':True,'decision_authority':False}
