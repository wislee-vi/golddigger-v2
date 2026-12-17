"""Offline checks for future quote evidence. Does not contact or trust a feed."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from math import isfinite
import re
IST=timezone(timedelta(hours=5,minutes=30))
def utc(value):
    if not isinstance(value,str) or not value.endswith('Z'):raise ValueError('require UTC Z timestamp')
    d=datetime.fromisoformat(value[:-1]+'+00:00')
    return d

def check(master,q,decided_at,*,max_age=timedelta(seconds=3)):
    # Both inputs are assumed to be read from the approved capture pipeline.
    # A passed check proves consistency, not provider authenticity.
    fields=('provider','security_id','expiry','strike','side','lot')
    try:
        if any(not q.get(k) or q[k]!=master.get(k) for k in fields):return 'identity_mismatch'
        if type(q['strike']) is not int or type(q['lot']) is not int or min(q['strike'],q['lot'])<1 or q['side'] not in ('CE','PE'):
            return 'identity_mismatch'
        if not re.fullmatch(r'[0-9a-f]{64}',master['pinned_sha256']) or master['pinned_sha256']!=q['master_sha256']:
            return 'master_mismatch'
        decision=utc(decided_at)
        published,received=utc(q['published_at']),utc(q['received_at'])
        master_received=utc(master['received_at'])
        if not published<=received<=decision or master_received>received:return 'future_or_invalid_clock'
        if not (master['session']==published.astimezone(IST).date().isoformat()==decision.astimezone(IST).date().isoformat()):
            return 'master_session_mismatch'
        if decision-published>max_age:return 'stale_quote'
        if q['packet_kind']!='depth':return 'not_depth'
        bid,ask=q['bid'],q['ask']
        if any(type(x) not in (int,float) or not isfinite(x) for x in (bid,ask)) or not 0 < bid <= ask:
            return 'invalid_quote'
        if any(type(q[k]) is not int or q[k]<1 for k in ('bid_size','ask_size')):return 'missing_size'
    except (ValueError,TypeError,KeyError,OverflowError):
        return 'missing_or_invalid_evidence'
    return 'eligible_for_research'

def outcome_status(outcome,*,decision,completed_through):
    try:
        t,end,available,cutoff=map(utc,(decision,outcome['ended_at'],outcome['available_at'],completed_through))
        if not t<end<=available<=cutoff:return 'unmatured_or_invalid'
        if outcome.get('complete_quote_path') is not True:return 'unresolved_quote_gap'
    except (ValueError,TypeError,KeyError):
        return 'missing_or_invalid_evidence'
    return 'eligible_for_research'

