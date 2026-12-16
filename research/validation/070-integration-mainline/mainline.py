"""Pinned research integration baseline; no production or model promotion."""
import hashlib,json
from pathlib import Path
from native_handoff import research_replay
from unified_project import evidence_report
from tiered import archived_days,fit,prediction_event
from feedback import outcome,boundary
from experience_ledger import review
ROOT=Path('/srv/gdv2-research')
DEPS=('003-wp01-contracts','005-wp03-execution','036-ml-unification','044-predictive-validation','053-unf-direct-foundation','057-unf-atomic-cycle','059-regime-router','063-causal-feature-store','064-causal-neural-integration','065-evidence-tiered-learning','066-multihorizon-feedback','067-experience-ledger')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_manifest(path):
    m=json.loads(Path(path).read_text()); base=ROOT.resolve()
    if not m:raise ValueError('empty integration manifest')
    for name,expected in m.items():
        p=ROOT/name
        if p.is_symlink() or not p.resolve().is_relative_to(base) or digest(p)!=expected:raise ValueError('integration dependency changed: '+name)
    return hashlib.sha256(json.dumps(m,sort_keys=True).encode()).hexdigest()
def smoke():
    build=check_manifest(Path(__file__).with_name('dependencies.json'))
    evidence=evidence_report()
    days=archived_days(); model=fit(days,15); day=model.evaluation_dates[0]; bars=days[day]; i=60
    asof=boundary(day,i); mature=boundary(day,i+15)
    engine,journal=research_replay(max_events=32)
    try:
        native=engine.retrospective('integration-native',asof,asof)
        pred=prediction_event(model,day,i,{k:bars[k] for k in range(i+1)},asof,'integration-proxy')
        journal.append(pred)
        before=review(journal,pred.received)
        actual=outcome(model,day,i,bars,mature,pred);journal.append(actual)
        after=review(journal,actual.received)
        return {'build_sha256':build,'source_count':len(evidence['sources']),'native_count':native['native_count'],'native_abstentions':native['abstentions'],'frames':len(native['context']['bars']),'pending_before_maturity':before['pending'],'matured_after':after['matured'],'journal_events':len(list(journal.replay(actual.received))),'decision_authority':False,'production_certified':False,'scope':'retrospective shadow smoke; no native prediction or execution claim'}
    finally:journal.close()
if __name__=='__main__':print(json.dumps(smoke(),indent=2))
