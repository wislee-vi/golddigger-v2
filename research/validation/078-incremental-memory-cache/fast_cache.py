"""Read-only research consumer of finalized daily replay manifests. No collectors or trade authority."""
from bisect import bisect_right
from collections import namedtuple
from pathlib import Path
from types import MappingProxyType
import json,hashlib,threading
from cache import ROOT,WINDOWS,aggregate,validate_ohlc,start,read
Snapshot=namedtuple('Snapshot','manifest_hash sources groups sessions')
class FastCache:
 def __init__(self,root=ROOT):
  self.root=Path(root); self.lock=threading.Lock(); self.snapshot=Snapshot('',MappingProxyType({}),MappingProxyType({}),())
 def refresh(self):
  with self.lock:
   before=self.snapshot; raw=(self.root/'manifest.json').read_bytes(); digest=hashlib.sha256(raw).hexdigest()
   if digest==before.manifest_hash:return {'added':0,'unchanged':True,'sessions':len(before.sessions)}
   m=json.loads(raw); days=tuple(sorted(m['sessions'])); sources={}; groups=dict(before.groups)
   if m['count']!=len(days) or not set(before.sessions).issubset(days):raise ValueError('manifest regression')
   for d in days:
    st=start(d)
    for n in ('nifty','vix'):
     x=m['sessions'][d]['series'][n]; path=f'sessions/{d}/{n}.json'; h=x['sha256']
     if x['path']!=path or x['rows']!=375:raise ValueError('source contract')
     key=(n,d); sources[key]=h
     if key in before.sources:
      if before.sources[key]!=h:raise ValueError('sealed source revision')
      continue
     doc,_=read(self.root/path,h); rows=doc['rows']
     if doc.get('series')!=n or doc.get('session')!=d or [r[0] for r in rows]!=list(range(st,st+375*60,60)):raise ValueError('incomplete or wrong series')
     for r in rows:validate_ohlc(r[1:])
     for w in WINDOWS:
      values=tuple(aggregate(rows,w)); groups[(n,d,w)]=(tuple(r[1] for r in values),values)
   if (self.root/'manifest.json').read_bytes()!=raw:raise ValueError('manifest changed during refresh; retry')
   self.snapshot=Snapshot(digest,MappingProxyType(sources),MappingProxyType(groups),days)
   return {'added':len(days)-len(before.sessions),'unchanged':False,'sessions':len(days)}
 def query(self,series,day,window,asof):
  snapshot=self.snapshot; ends,rows=snapshot.groups[(series,day,window)];return list(rows[:bisect_right(ends,asof)])
