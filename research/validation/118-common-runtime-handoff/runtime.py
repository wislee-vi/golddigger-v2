"""Extension of GD092r1 and GD111, research only."""
import json,sys,time,hashlib
from pathlib import Path
import qne, integrated
from jobs import Jobs

def run(out):
    out=Path(out)
    build=qne.verify_dependencies(); other=integrated.check_sources()
    source=json.loads(Path('/var/lib/gdv2-test/088-handoff/report.json').read_text())['qne_input']
    view=qne.make_view(qne.DB,qne.FEATURES,source['session'],source['asof'])
    if view!=source: raise ValueError('feature drift')
    actual=integrated.actual()
    key=hashlib.sha256(integrated.packed([view['view_sha256'],build,other,actual]).encode()).hexdigest()
    # Stable receipt for replay of this retrospective fixture only.
    j=qne.ProtectedJournal(out/'qne.sqlite3',max_events=100000)
    try: result=qne.cycle(j,view,view['asof'],build)
    finally: j.close()
    decision=integrated.gate(actual['provider'],'retrospective_only' if result['native_abstentions'] else 'unverified','unverified','unverified','absent')
    if decision['action']!='WAIT' or decision['execution_authority']: raise ValueError('authority violation')
    record={'key':key,'qne_cycle':result['cycle_id'],'native_interfaces':result['native_interfaces'],'native_abstentions':result['native_abstentions'],'feature_view_sha256':result['feature_view_sha256'],'provider':actual['provider'],'decision':decision,'production_certified':False}
    # Atomic immutable output; rerun must reproduce identical bytes.
    target=out/(key+'.json')
    if target.exists():
        if json.loads(target.read_text())!=record: raise ValueError('replay drift')
    else: qne.atomic(target,record)
    return record
if __name__=='__main__': print(integrated.packed(run(sys.argv[1])))
