"""Independent review dossier and refusal-only acceptance boundary.
No reviewer identities, credentials or approvals are fabricated."""
import hashlib,json,sqlite3,re
from pathlib import Path
V=Path('/srv/gdv2-research/validation')
D=Path('/var/lib/gdv2-test')
HOME=Path(__file__).parent
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(pack(x).encode()).hexdigest()
def filehash(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def verify(base,pins):
 if not pins:raise ValueError('missing pins')
 for name,h in pins.items():
  p=base/name
  if Path(name).is_absolute() or '..' in Path(name).parts or p.resolve()!=p or not p.is_file() or filehash(p)!=h:raise ValueError('evidence drift '+name)
 return len(pins)
def findings():
 a=json.loads((HOME/'review-inputs.json').read_text())
 records=a['records']
 if set(records)!={str(i) for i in range(106,117)}:raise ValueError('missing registered package')
 for n,r in records.items():
  if r.get('production_certified') is not False:raise ValueError('unexpected authority')
  if not r.get('limitations'):raise ValueError('missing limitations '+n)
 # Preserve each recorded limitation verbatim; not a claim that each is a distinct defect.
 return [{'id':f'GD{n}-{i+1:02d}','package':n,'finding':s,'status':'OPEN_UNREVIEWED','disposition':None} for n,r in sorted(records.items()) for i,s in enumerate(r['limitations'])]
def assess(levels,gates,issues,reviews):
 if set(levels)!={f'L{i}' for i in range(1,6)} or set(gates)!={f'G{i:02}' for i in range(1,16)}:raise ValueError('incomplete checklist')
 if not isinstance(issues,list) or not isinstance(reviews,list):raise ValueError('schema')
 # No trusted reviewer registry or independent signing authority has been established.
 # Unauthenticated assertions are rejected rather than converted into approvals.
 if reviews:raise ValueError('no authorized independent reviewer registry')
 if any(x.get('status')!='OPEN_UNREVIEWED' or x.get('disposition') is not None for x in issues):raise ValueError('unverified disposition')
 return {'gate':'G14','status':'BLOCKED','quality_review':'PENDING','risk_review':'PENDING','independent_acceptance':False,'release_authority':False,'production_certified':False,'open_findings':len(issues),'incomplete_levels':[k for k,v in levels.items() if v!='PASS'],'unaccepted_gates':[k for k,v in gates.items() if v!='PASS'],'reason':'No independently authenticated quality and risk decisions; release evidence incomplete'}
def dossier():
 a=json.loads((HOME/'review-inputs.json').read_text())
 n=verify(V,a['source_pins']);m=verify(D,a['artifact_pins'])
 report=json.loads((D/'113-certification/report.json').read_text())
 if report['production_certified'] is not False:raise ValueError('unexpected certification')
 issues=findings()
 decision=assess(report['levels'],{k:v['status'] for k,v in report['gates'].items()},issues,[])
 return {'scope':'engineering-prepared independent review dossier','source_files_verified':n,'artifacts_verified':m,'packages':len(a['records']),'input_sha256':filehash(HOME/'review-inputs.json'),'findings':issues,'decision':decision,'execution_authority':False,'production_certified':False}
if __name__=='__main__':print(pack(dossier()))
