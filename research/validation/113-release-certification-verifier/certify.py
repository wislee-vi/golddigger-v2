"""Offline, refusal-only release dossier for the current research build.
No certificate signing, promotion, order authority, or external approval inference.
A future independently reviewed release needs a new, explicitly approved verifier.
"""
import hashlib,json,re,stat,sys
from pathlib import Path
from datetime import datetime,timezone
V=Path('/srv/gdv2-research/validation')
D=Path('/var/lib/gdv2-test')
HOME=Path(__file__).parent
GATES={
'G01':('Full regression and integration','284 historical corrected test executions; integrated fixture tests','Independent full-system regression and disposition'),
'G02':('Authenticated data and held quotes','Raw provider mapping and invalid-depth quarantine','Authenticated regular-session depth, source time and continuous held quotes'),
'G03':('Reproducible causal manifest','GD104 model states and predictions reproduced','Complete production pipeline provenance and independent leakage audit'),
'G04':('Net expectancy','No accepted forward trades','Positive independent stateful net expectancy with uncertainty'),
'G05':('Untouched holdout','Protocol frozen; no accepted holdout observations','Untouched chronological holdout and independent review'),
'G06':('Cost and latency stress','Synthetic accounting and component latency measured','Effective-date cost reconciliation and executable quote/latency stress'),
'G07':('Risk and exposure','Whole-lot, cash and synthetic reconciliation tests','Pooled risk, authenticated fills, position and gap reconciliation'),
'G08':('Concentration','No accepted forward trades','Concentration and largest-winner removal analysis'),
'G09':('Forward paper sessions','Frozen minimum: 30','At least 30 independently accepted forward sessions'),
'G10':('Reconciled forward trades','Frozen minimum: 50','At least 50 independently accepted reconciled trades; no forced entries'),
'G11':('Operational recovery','Detached research jobs, checkpoint and duplicate recovery','Full system recovery, kill switch, backup restore and rollback'),
'G12':('Production approval','Research implementation authorization only','Explicit separate production promotion approval'),
'G13':('Advisory independence','Isolated advisory-inert fixture','Full system parity with advisory absent or failing'),
'G14':('Independent disposition','Engineering evidence retained','Independent quality and risk review of all concerns'),
'G15':('Forward flag validation','Frozen minimum: 30','At least 30 accepted flag sessions; precision/lift and independent approval')}
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def filehash(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def verify(base,pins,root_owned=False):
 if not isinstance(pins,dict) or not pins:raise ValueError('missing pins')
 base=Path(base).resolve()
 for name,h in pins.items():
  p=base/name
  if Path(name).is_absolute() or '..' in Path(name).parts or p.resolve()!=p or not p.is_file() or not isinstance(h,str) or not re.fullmatch('[0-9a-f]{64}',h):raise ValueError('invalid pin')
  if root_owned:
   s=p.stat()
   if s.st_uid!=0 or s.st_mode&0o022:raise ValueError('untrusted source')
  if filehash(p)!=h:raise ValueError('hash mismatch '+name)
 return len(pins)
def count(x):
 if type(x) is not int or x<0:raise ValueError('invalid count')
 return x
def decision(evidence,forward,levels):
 if set(levels)!={'L1','L2','L3','L4','L5'} or any(x not in ('PARTIAL','BLOCKED','NOT_RUN','FAIL','PASS') for x in levels.values()):raise ValueError('invalid levels')
 if evidence is not True:raise ValueError('unverified evidence')
 keys=('accepted_forward_sessions','accepted_forward_trades','accepted_forward_flag_sessions')
 counts={k:count(forward[k]) for k in keys}
 if any(forward.get(k) is not False for k in ('execution_authority','production_certified','independent_review')):raise ValueError('unexpected approval or authority')
 # This current-build verifier never credits self-reported counters as independent acceptance.
 gates={k:{'title':t,'available_evidence':a,'required_evidence':b,'status':'BLOCKED'} for k,(t,a,b) in GATES.items()}
 for g,k,n in zip(('G09','G10','G15'),keys,(30,50,30)):
  gates[g]['reported_count']=counts[k];gates[g]['required_count']=n
  gates[g]['remaining_count']=max(0,n-counts[k])
 return {'decision':'NO_GO','certification':'NOT_CERTIFIED','gates':gates,'gates_passed':0,'gates_required':15,'levels':levels,'independent_acceptance':False,'production_approval':False,'execution_authority':False,'production_certified':False}
def evaluate():
 manifest=json.loads((HOME/'inputs.json').read_text())
 n=verify(V,manifest['source_pins'],True)
 m=verify(D,manifest['artifact_pins'])
 evidence=json.loads((HOME/'registered-evidence.json').read_text())
 if sorted(evidence)!=[str(i) for i in range(106,113)]:raise ValueError('missing work packages')
 if any(a.get('production_certified') is not False for a in evidence.values()):raise ValueError('invalid work package authority')
 forward=json.loads((D/'112-forward/report.json').read_text())
 integrated=json.loads((D/'111-integration/report.json').read_text())
 if forward!=evidence['112']['result'] or integrated['levels']!=evidence['111']['five_level_status']:raise ValueError('report disagreement')
 if integrated['independent_acceptance'] is not False or integrated['production_certified'] is not False:raise ValueError('unexpected release authority')
 out=decision(True,forward,integrated['levels'])
 out.update({'scope':'current isolated research build; refusal-only','source_files_verified':n,'artifacts_verified':m,'work_packages_verified':len(evidence),'prior_successful_test_executions':342,'registered_evidence_sha256':filehash(HOME/'registered-evidence.json'),'input_manifest_sha256':filehash(HOME/'inputs.json')})
 return out
if __name__=='__main__':
 try:print(pack(evaluate()))
 except Exception as e:
  print(pack({'decision':'NO_GO','certification':'NOT_CERTIFIED','production_certified':False,'execution_authority':False,'error':type(e).__name__+': '+str(e)}));sys.exit(2)
 # Exit 1 intentionally means release refused; 2 means verification error.
 sys.exit(1)
