"""Offline research event journal. No execution authority."""
import sqlite3, json, hashlib
from dataclasses import dataclass
from datetime import datetime, timezone

KINDS={'market','intelligence','risk','outcome','feedback','health'}
def utc(s):
    t=datetime.fromisoformat(s)
    if t.tzinfo is None: raise ValueError('timezone required')
    return t.astimezone(timezone.utc).isoformat()
@dataclass(frozen=True)
class Event:
    event_id:str
    kind:str
    source:str
    occurred:str
    received:str
    provenance:str
    mode:str
    payload:dict
    def canonical(self):
        if self.kind not in KINDS or self.mode not in ('synthetic','retrospective','observed'): raise ValueError('invalid classification')
        if not all(isinstance(x,str) and 0<len(x)<=256 for x in (self.event_id,self.source,self.provenance)): raise ValueError('invalid identity')
        a,b=utc(self.occurred),utc(self.received)
        if a>b: raise ValueError('future event')
        if not isinstance(self.payload,dict): raise ValueError('payload')
        raw=json.dumps(dict(event_id=self.event_id,kind=self.kind,source=self.source,occurred=a,received=b,provenance=self.provenance,mode=self.mode,payload=self.payload),sort_keys=True,separators=(',',':'),allow_nan=False)
        if len(raw.encode())>65536: raise ValueError('oversized event')
        return raw
class Journal:
    def __init__(self,path,max_events=100000):
        self.db=sqlite3.connect(path); self.max_events=max_events
        self.db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, received TEXT NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL)')
    def append(self,event):
        raw=event.canonical(); digest=hashlib.sha256(raw.encode()).hexdigest()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            old=self.db.execute('SELECT digest,body FROM events WHERE id=?',(event.event_id,)).fetchone()
            if old:
                if old!=(digest,raw): raise ValueError('conflicting event identity')
                return False
            if self.db.execute('SELECT count(*) FROM events').fetchone()[0]>=self.max_events: raise OverflowError('journal full')
            self.db.execute('INSERT INTO events(id,received,body,digest) VALUES(?,?,?,?)',(event.event_id,utc(event.received),raw,digest))
        return True
    def replay(self,as_of):
        for raw,digest in self.db.execute('SELECT body,digest FROM events WHERE received<=? ORDER BY received,seq',(utc(as_of),)):
            if hashlib.sha256(raw.encode()).hexdigest()!=digest: raise ValueError('integrity mismatch')
            yield json.loads(raw)
    def close(self): self.db.close()
