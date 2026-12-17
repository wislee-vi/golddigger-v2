"""Offline component integration, fail closed. No admission or order interface."""
import json,sqlite3,hashlib,tempfile,time,statistics,resource
from pathlib import Path
from accounting import Book,Fill
from adapter import ingest
from evidence import Journal
from jobs import Jobs
from provenance import verify,file_hash
V=Path('/srv/gdv2-research/validation')
D=Path('/var/lib/gdv2-test')
NAMES=('106-multiposition-accounting','107-provider-evidence-adapter','108-full-baseline-regression','109-model-provenance','110-persistent-job-recovery')
def read(p):return json.loads(p.read_text())
def packed(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(x):return hashlib.sha256(packed(x).encode()).hexdigest()
def gate(provider,model,risk,position,review,advisory=None):
 # Advisory is deliberately inert. This candidate has no market authority.
 reasons=[]
 if provider!='independently_authenticated_current_depth':reasons.append('quote_evidence')
 if model!='independently_accepted':reasons.append('model_acceptance')
 if risk!='independently_reconciled':reasons.append('pooled_risk')
 if position!='independently_reconciled':reasons.append('position_reconciliation')
 if review!='independent_approval':reasons.append('independent_review')
 reasons.append('research_only')
 return {'action':'WAIT','reasons':reasons,'execution_authority':False,'production_certified':False}
def check_sources():
 p=Path(__file__).with_name('dependencies.json');pins=read(p);verify(V,pins);return sha(pins)
def actual():
 ref=read(Path(__file__).with_name('references.json'))
 for n,h in ref.items():
  if file_hash(D/n)!=h:raise ValueError('evidence drift '+n)
 q=read(D/'107-provider/report.json');m=read(D/'109-provenance/manifest.json')
 if q['execution_authority'] is not False or m['execution_authority'] is not False or not m['predictions_exact'] or not m['model_states_exact']:raise ValueError('invalid research evidence')
 j=sqlite3.connect((D/'110-recovery/jobs.sqlite3').as_uri()+'?mode=ro',uri=True)
 try:
  assert j.execute('pragma integrity_check').fetchone()==('ok',)
  counts=j.execute('select id,count(*) from steps group by id order by id').fetchall()
  if counts!=[('recovery-110-canary',3),('recovery-110-evidence',3)]:raise ValueError('recovery evidence')
 finally:j.close()
 return {'provider':q['result']['status'],'master_contracts':q['contracts'],'model_states':sum(len(a['state']) for a in m['model_states']),'model_reproduced':True,'recovered_jobs':len(counts),'decision':gate(q['result']['status'],'retrospective_only','unverified','unverified','absent')}
H=b'EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,UNDERLYING_SYMBOL,LOT_SIZE,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE\nNSE,D,123,OPTIDX,NIFTY,5,2027-01-26,25000,CE\n'
T='2026-12-16T05:00:00Z';Q='2026-12-16T05:00:01Z'
def packet(bid=100,ask=101):
 return packed({'status':'success','data':{'NSE_FNO':{'123':{'depth':{'buy':[{'price':bid,'quantity':5}],'sell':[{'price':ask,'quantity':5}]}}}}}).encode()
def scenario(base,bad=False,advisory=None):
 base=Path(base);j=Journal(base/'provider.db')
 try:q=ingest(j,H,T,packet(102 if bad else 100),Q,'123',T,'fixture');audit=j.audit()
 finally:j.close()
 b=Book(base/'ledger.db','synthetic-integration',1000000);k=Jobs(base/'jobs.db')
 try:
  decision=gate(q['status'],'retrospective_only','unverified','unverified','absent',advisory)
  assert decision['action']=='WAIT' and not decision['execution_authority']
  k.submit('cycle','recovery-canary');k.checkpoint('cycle',0,{'decision':decision,'provider_status':q['status']})
  # Separate synthetic accounting exercise; no simulated admission from provider response.
  if not bad:
   for f in (Fill('a','fixture-ce','BUY',10,5,1000,100,1),Fill('b','fixture-pe','BUY',5,5,2000,100,2),Fill('c','fixture-ce','SELL',5,5,1200,100,3)):
    b.append(f)
   assert b.reconcile()['cash_paise']==985700
  state=b.reconcile();k.checkpoint('cycle',1,{'ledger':state});k.checkpoint('cycle',2,{'audit':audit})
  result=k.status('cycle');assert result['completed_steps']==3
  return {'decision':decision,'provider_status':q['status'],'ledger':state,'events':audit['events'],'checkpoints':result['completed_steps']}
 finally:b.close();k.close()
def report():
 build=check_sources();a=actual();samples=[]
 for i in range(10):
  with tempfile.TemporaryDirectory() as d:
   t=time.perf_counter();r=scenario(d);samples.append(time.perf_counter()-t)
 with tempfile.TemporaryDirectory() as d:bad=scenario(d,True)
 return {'scope':'isolated research integration only','build':build,'actual_evidence':a,'synthetic_normal':r,'synthetic_adverse':bad,'performance':{'runs':len(samples),'median_ms':statistics.median(samples)*1000,'max_ms':max(samples)*1000,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},'levels':{'L1':'PARTIAL','L2':'PARTIAL','L3':'PARTIAL','L4':'BLOCKED','L5':'BLOCKED'},'independent_acceptance':False,'production_certified':False}
if __name__=='__main__':print(packed(report()))
