"""Offline integration fixture only. No observed market data, no order or paper-fill authority."""
from datetime import date, datetime, timedelta
from fractions import Fraction
from core.contracts import IST, Instrument, Opportunity, Reason, Side, Status
from execution import Candle, replay
from risk import Costs, Evidence, LittleRat

C, S = 'a'*64, 'b'*64
T = datetime(2026, 3, 2, 10, tzinfo=IST)
M = timedelta(minutes=1)
I = Instrument(date(2026, 4, 28), 25000, Side.CE, 50)

def setup():
    book = LittleRat('baseline', C, Costs(.005, 100))
    proposal = Opportunity(timestamp=T, available_at=T, candidate_hash=C, source_hash=S,
        schema_version=1, reason_codes=(Reason.PROPOSED,), opportunity_id='synthetic-075',
        instrument=I, entry=100, stop=90, target=150)
    evidence = Evidence(I, True, True, 'golden', 'trend', 95, False, 'synthetic-fixture')
    return book, proposal, evidence

def bars():
    return [Candle(I,T+M,100,120,99,110,1000,1000,'c'*64),
            Candle(I,T+2*M,110,151,109,140,1000,1000,'d'*64)]

def run():
    book, proposal, evidence = setup()
    decision, plan, why = book.decide(proposal,evidence,S)
    if not decision.approved or plan is None:
        raise ValueError('fixture risk declined: '+why)
    result = replay(proposal,decision,bars(),slip_bps=50,round_trip_fee=100)
    if not result.valid or len(result.events)!=2 or result.net is None:
        raise ValueError('fixture replay did not close')
    entry, exit = result.events
    opened = book.fill(entry)
    if opened.status is not Status.OPEN:
        raise ValueError('entry violates reserved risk')
    marked = book.observe(opened.position,T+2*M,'c'*64,110,True)
    if marked.status is not Status.OPEN:
        raise ValueError('fixture mark invalid')
    closed, net, r = book.fill(exit)
    if closed.status is not Status.CLOSED or book.position is not None or book.pending is not None:
        raise ValueError('unreconciled position')
    if net != Fraction(result.net) or book.closed.equity != 100000+net:
        raise ValueError('execution/risk ledger mismatch')
    return dict(mode='synthetic_fixture_only',quantity=decision.quantity,entry=entry.price,
        exit=exit.price,gross=str(result.gross),fees=str(result.fees),net=str(result.net),
        equity=str(book.closed.equity),risk_reason=why,exit_reason=result.reason,
        risk_multiple=str(r),reconciled=True,executable_market_fill=False,
        paper_fill_authority=False,real_order_authority=False,production_certified=False)
