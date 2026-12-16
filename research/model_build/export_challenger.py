import inspect,json
from pathlib import Path
from tiered import archived_days,fit,feature,examples,HORIZONS
from kernel import predict
days=archived_days(); models={}; n=0
for h in HORIZONS:
 m=fit(days,h)
 z=inspect.getclosurevars(dict(m.models)['fidelity']).nonlocals
 specs={'stats':inspect.getclosurevars(m.transform).nonlocals['stats'],'anchors':z['anchors'],'width':inspect.getclosurevars(z['encode']).nonlocals['width'],'temperature':m.temperatures[1],'fit_sha256':m.fit_sha256}
 for _,_,x,y in examples(days,m.evaluation_dates,h,'direction'):
  from predictive_validation.study import soften
  actual=predict(specs,x)
  expected=soften(dict(m.models)['fidelity'](m.transform(x)),m.temperatures[1])
  assert max(abs(a-b) for a,b in zip(actual,expected))<1e-12
  n+=1
 models[str(h)]=specs
Path('kernel.json').write_text(json.dumps(models,sort_keys=True,allow_nan=False)+'\n')
print('Kernel matched',n,'archived forecasts across five horizons')
