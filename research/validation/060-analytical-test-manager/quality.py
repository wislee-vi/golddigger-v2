import re,json,pathlib,hashlib

def summarize(log,exit_code):
    suites=re.findall(r'^Ran (\d+) tests?\b',log,re.M)
    outcomes=re.findall(r'^(OK|FAILED)(?: \(([^\n]*)\))?\s*$',log,re.M)
    failures=sum(int(n) for _,detail in outcomes for n in re.findall(r'(?:failures|errors)=(\d+)',detail))
    skipped=sum(int(n) for _,detail in outcomes for n in re.findall(r'skipped=(\d+)',detail))
    complete=bool(suites) and len(suites)==len(outcomes)
    status='PASS' if exit_code==0 and complete and not failures and not skipped and all(x[0]=='OK' for x in outcomes) else 'FAIL' if exit_code or failures else 'INCOMPLETE'
    return dict(status=status,tests=sum(map(int,suites)),failures=failures,skipped=skipped,suites=len(suites),exit=exit_code,log_sha256=hashlib.sha256(log.encode()).hexdigest())

def report(directory):
    rows={}
    for p in sorted(pathlib.Path(directory).glob('*.event.json')):
        try:
            d=json.loads(p.read_text()); log=p.with_suffix('.log').read_text(); rows[p.name[:-11]]=summarize(log,d['exit'])
        except (OSError,ValueError,KeyError,TypeError): rows[p.name[:-11]]={'status':'INCOMPLETE'}
    return {'jobs':rows,'counts':{s:sum(v['status']==s for v in rows.values()) for s in ('PASS','FAIL','INCOMPLETE')},'release_certified':False}
if __name__=='__main__':
    import sys
    print(json.dumps(report(sys.argv[1]),indent=2))
