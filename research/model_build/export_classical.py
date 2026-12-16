import inspect,json,math
from pathlib import Path
from tiered import archived_days,fit,feature,examples,HORIZONS
from predictive_validation import study
from forecast import probability
days=archived_days()
artifact={'format':1,'purpose':'direction_shadow_only','classes':['up','down','range'],'models':{}}
n=0
for h in HORIZONS:
 m=fit(days,h)
 transform=inspect.getclosurevars(m.transform).nonlocals
 pred=inspect.getclosurevars(dict(m.models)['classical']).nonlocals['predict']
 w=inspect.getclosurevars(pred).nonlocals['weights']
 spec={'stats':transform['stats'],'weights':w,'temperature':m.temperatures[0],'fit_sha256':m.fit_sha256,'trained_through':m.training_dates[-1],'calibrated_through':m.calibration_dates[-1]}
 for d,i,x,_ in examples(days,m.evaluation_dates,h,'direction'):
  expect=m.predict(d,x)['classical']
  got=probability(spec,feature(days[d],i))
  assert max(abs(a-b) for a,b in zip(expect,got))<1e-12
  n+=1
 artifact['models'][str(h)]=spec
Path('model.json').write_text(json.dumps(artifact,sort_keys=True,allow_nan=False)+'\n')
print('Frozen classical probabilities match the research model for',n,'archived predictions')
