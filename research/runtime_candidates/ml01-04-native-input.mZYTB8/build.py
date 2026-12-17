from dataclasses import asdict
from datetime import datetime,timezone
from train import archived_days,sample,fit,model_digest,DB,CUTOFF,I,H
from adapter import *
import sqlite3
days=archived_days();dates=sorted(days)
if len(dates)!=56 or dates[-1]>=CUTOFF:raise ValueError('training scope')
with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
    for d in dates:
        t=start(d);n=I+H+1
        rows=c.execute("select end,c from index_bars where series='nifty' and session=? and window=1 and end<=? order by end",(d,t+n*60)).fetchall()
        if rows!=[(t+(i+1)*60,days[d][i]) for i in range(n)]:raise ValueError('training candle archive mismatch')
s=[sample(d,days[d]) for d in dates]
ref=REF.read_bytes(); ref_hash=hashbytes(ref);ref=json.loads(ref)
models={}
for k in MODELS:
    pair=fit(k,s[:34],s[35:43],s[44]['t'])
    ids=[model_digest(q) for q in pair]
    if ids!=ref['models'][k]['fit_sha256']:raise ValueError('GD093 fit parity')
    models[k]={'source_sha256':REGISTRY[k].sha256,'fit_sha256':ids,'fit':[encode(asdict(q)) for q in pair]}
m={'scope':'retrospective_underlying_only','cutoff':CUTOFF,'training_last':dates[33],'calibration_last':dates[42],'approved_training_evidence_sha256':ref_hash,
  'frozen_at':datetime.now(timezone.utc).isoformat(),'execution_authority':False,'models':models}
Path('model.json').write_text(canonical(m)+'\n')
print('all eight native fitted model hashes reproduce GD093', dates[33], dates[42])
