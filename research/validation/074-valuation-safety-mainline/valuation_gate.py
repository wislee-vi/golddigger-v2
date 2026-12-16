"""Valuation and execution boundary for integrated offline research."""
from datetime import datetime,timedelta,timezone
from valuation.fair_value import Contract,Snapshot,estimate
from valuation.scenarios import Path,evaluate
from fusion_mainline import run
from core.contracts import Opportunity,Instrument,Side,Reason,IST
from risk import LittleRat,Costs
from unified_project import worst_case
from execution import Candle
from datetime import date

def unavailable(decision):
    if decision.get('execution_allowed') is not False or decision.get('decision_authority') is not False:raise ValueError('research boundary')
    v=estimate(datetime.now(timezone.utc),None)
    return {'valuation':v,'scenario':{'abstain':True,'reason':'no_authenticated_option_paths'},'action':'WAIT','risk_approved':False,'execution_allowed':False}

def synthetic():
    # Explicitly fabricated unit-test inputs; never combined with observed predictions.
    t=datetime(2026,3,2,10,tzinfo=IST); c=Contract('fixture','CE',100,t+timedelta(days=30),10)
    s=Snapshot(c,t,t,100,1.9,2,20,.04,.01,.18,.22,'synthetic fixture',True,.1,30,.05)
    paths=[Path(c,t-timedelta(days=i),t-timedelta(days=i)+timedelta(minutes=1),.01,((.95,1.6,1.4),),'fixture') for i in range(1,21)]
    v=estimate(t,s); sc=evaluate(t,s,paths,horizon=1,regime='fixture',target=3,stop=1.7,risk_allowed=False)
    # Existing independent risk engine is used only for a missing-evidence veto.
    inst=Instrument(date(2026,4,28),25000,Side.CE,50)
    o=Opportunity(timestamp=t,available_at=t,candidate_hash='a'*64,source_hash='b'*64,schema_version=1,reason_codes=(Reason.PROPOSED,),opportunity_id='fixture-074',instrument=inst,entry=100,stop=90,target=150)
    book=LittleRat('baseline','a'*64,Costs(.005,100)); risk,plan,why=book.decide(o,None,'b'*64)
    # Refused risk decision must not generate an executable fill, even with a candle.
    bar=Candle(inst,t+timedelta(minutes=1),100,160,85,105,200,500,'c'*64)
    out=worst_case(o,risk,[bar])
    return {'mode':'synthetic','valuation_reason':v['reason'],'valuation_band':v['premium_band'],'scenario_reason':sc['reason'],'scenario_sessions':sc['sessions'],'risk_reason':why,'risk_approved':risk.approved,'plan_present':plan is not None,'replay_reason':out.reason,'net_estimate':out.candle_net_estimate,'executable_fill':out.executable_fill,'execution_allowed':False}

def smoke():
    r=run();return {'retrospective':unavailable(r['decision']),'synthetic':synthetic(),'production_certified':False}
