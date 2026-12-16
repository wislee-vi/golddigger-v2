"""Atomic persistence of complete native shadow cycles, no execution authority."""
import hashlib,json
from neural_fabric.journal import utc
from ml_shadow import REGISTRY

def commit_cycle(journal,cycle_id,events):
    events=tuple(events)
    if not isinstance(cycle_id,str) or not cycle_id or len(cycle_id)>100: raise ValueError('cycle identity')
    if len(events)!=12 or {e.event_id for e in events}!={cycle_id+':'+k for k in REGISTRY}: raise ValueError('incomplete cycle')
    prepared=[]
    for e in events:
        k=e.payload.get('model_id')
        if k not in REGISTRY or e.event_id!=cycle_id+':'+k or e.kind!='intelligence' or e.source!='ml_shadow' or e.provenance!=REGISTRY[k].sha256 or e.payload.get('shadow_only') is not True or e.payload.get('decision_authority') is not False: raise ValueError('invalid shadow result')
        raw=e.canonical(); prepared.append((e.event_id,utc(e.received),raw,hashlib.sha256(raw.encode()).hexdigest()))
    if len({(utc(e.occurred),utc(e.received)) for e in events})!=1: raise ValueError('mixed cycle timestamps')
    with journal.db:
        journal.db.execute('BEGIN IMMEDIATE')
        existing=[journal.db.execute('SELECT body,digest FROM events WHERE id=?',(i,)).fetchone() for i,_,_,_ in prepared]
        if any(existing):
            if all(old==(row[2],row[3]) for old,row in zip(existing,prepared)): return False
            raise ValueError('partial or conflicting cycle')
        if journal.db.execute('SELECT count(*) FROM events').fetchone()[0]+12>journal.max_events: raise OverflowError('journal full')
        journal.db.executemany('INSERT INTO events(id,received,body,digest) VALUES(?,?,?,?)',prepared)
    return True
