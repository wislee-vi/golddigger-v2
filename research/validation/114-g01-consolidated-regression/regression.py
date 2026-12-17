"""Pinned sequential cross-component regression. Read-only sources; no release authority."""
import ast,hashlib,json,os,re,resource,subprocess,sys,time
from pathlib import Path
V=Path('/srv/gdv2-research/validation'); H=Path(__file__).parent
def hashfile(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def verify():
 pins=json.loads((H/'dependencies.json').read_text())
 for n,h in pins.items():
  p=V/n
  if p.resolve()!=p or not p.is_file() or hashfile(p)!=h:raise ValueError('source drift '+n)
  if p.suffix=='.py':ast.parse(p.read_text(),filename=n)
 return len(pins)
def suite(out,name,cmd,paths,expected,historical=False):
 env={'PATH':'/usr/bin:/bin','PYTHONPATH':':'.join(str(V/x) for x in paths),'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','HOME':'/tmp'}
 t=time.monotonic()
 try:
  a=subprocess.run(cmd,cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
  raw=a.stdout;rc=a.returncode
 except subprocess.TimeoutExpired as e:raw=e.stdout or b'';rc=124
 log=out/(name+'.log')
 with log.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 txt=raw.decode(errors='replace')
 if historical:
  before,sep,after=txt.partition('CORRECTED')
  reproduced=before.count("ROOT_CAUSE ['no_hunter_signal']")
  total=sum(map(int,re.findall(r'Ran (\d+) tests? in',sep+after)))
  good=bool(sep) and reproduced==4 and after.count('\nOK\n')==4 and 'FAILED' not in after
 else:
  total=sum(map(int,re.findall(r'Ran (\d+) tests? in',txt)))
  good='FAILED' not in txt and '\nOK\n' in txt
  reproduced=0
 result={'suite':name,'exit':rc,'passed':rc==0 and total==expected and good,'test_executions':total,'expected':expected,'historical_failures_reproduced':reproduced,'seconds':time.monotonic()-t,'log_sha256':hashfile(log)}
 print(json.dumps(result,sort_keys=True),flush=True)
 return result
def run(out):
 n=verify();results=[]
 p='108-full-baseline-regression'
 results.append(suite(out,'108-variants',['/bin/bash',str(V/p/'variants.sh')],[],131,True))
 results.append(suite(out,'108-composed',['/bin/bash',str(V/p/'validate.sh')],[],153))
 a='106-multiposition-accounting';b='107-provider-evidence-adapter';e='089-prospective-evidence-store';m='109-model-provenance';j='110-persistent-job-recovery';i='111-integrated-system-validation';f='112-prospective-validation';c='113-release-certification-verifier'
 for name,paths,count in [(e,[e],7),(a,[a],10),(b,[b,e],12),(m,[m],8),(j,[j],8),(i,[i,a,b,e,m,j],8),(f,[f],12),(c,[c],10)]:
  results.append(suite(out,name,['/usr/bin/python3','-B','-m','unittest','discover','-s',str(V/name/'tests'),'-v'],paths,count))
 n2=verify();assert n==n2
 report={'scope':'pinned GD089 and GD106-113 consolidated research regression','source_pins_verified':n,'suites':results,'passed':all(r['passed'] for r in results),'successful_test_executions':sum(r['test_executions'] for r in results if r['passed']),'suite_failures':[r['suite'] for r in results if not r['passed']],'peak_child_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'independent_acceptance':False,'production_certified':False,'execution_authority':False}
 with (out/'report.json').open('x') as file:json.dump(report,file,sort_keys=True,indent=2);file.flush();os.fsync(file.fileno())
 print(json.dumps(report,sort_keys=True),flush=True)
 return 0 if report['passed'] else 1
if __name__=='__main__':sys.exit(run(Path(sys.argv[1])))
