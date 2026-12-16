import json, math
from pathlib import Path
from fusion_mainline import run, H
from unified_project import evidence_report
from valuation_gate import unavailable

def package(replay, evidence):
    if replay['production_certified'] is not False or any(replay['decision'].get(k) is not False for k in ('execution_allowed','decision_authority','risk_approved','independent_holdout')):
        raise ValueError('invalid historical-research boundary')
    if any(s['executable_quote_evidence'] is not False for s in evidence['sources'].values()):
        raise ValueError('unexpected evidence scope')
    if set(replay['reports']) != {str(h) for h in H} or replay['blocked']:
        raise ValueError('missing research horizon')
    scores={}
    for h,r in replay['reports'].items():
        a,b=(r['scores'][name] for name in ('classical','fusion'))
        if a['n']!=b['n'] or a['n']<=0 or not all(math.isfinite(s['log_loss']) for s in (a,b)):
            raise ValueError('incomparable research scores')
        scores[h]={'samples':a['n'],'evaluation_sessions':r['evaluation_sessions'],
                   'classical_log_loss':a['log_loss'],'fusion_log_loss':b['log_loss'],
                   'lower_log_loss':'fusion' if b['log_loss']<a['log_loss'] else ('classical' if a['log_loss']<b['log_loss'] else 'tie')}
    valuation=unavailable(replay['decision'])
    if valuation['action']!='WAIT' or valuation['execution_allowed'] is not False:
        raise ValueError('execution boundary violated')
    return {'scope':'historical_research_only','status':'historical_replay_verified',
            'development_sessions':replay['development_sessions'],'scores':scores,
            'sources':evidence['sources'],'candle_policy':evidence['execution_stress'],
            'independent_holdout':False,'observed_executable_fills':0,'option_pnl':None,
            'quote_capture':'optional_for_research_not_run','forward_paper':'optional_for_research_not_run',
            'action':'WAIT','decision_authority':False,'execution_allowed':False,'production_certified':False}

def build():
    return package(run(),evidence_report())

if __name__=='__main__':
    print(json.dumps(build(),indent=2,sort_keys=True,allow_nan=False))
