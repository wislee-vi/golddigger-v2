"""Replay latest actual finalized session into a temporary prior-session research DB."""
import json,sqlite3,tempfile,time,statistics,resource,hashlib
from pathlib import Path
from daily import merge,connect_ro
from cache import ROOT
base=Path('/var/lib/gdv2-test/077-cache/research.sqlite3');manifest=json.loads((ROOT/'manifest.json').read_bytes());latest=max(manifest['sessions']);results=[];noop=[]
with tempfile.TemporaryDirectory() as td:
 p=Path(td);prior=p/'prior.sqlite';out=p/'merged.sqlite'
 with connect_ro(base) as c,sqlite3.connect(prior) as d:
  c.backup(d);meta={k:json.loads(v) for k,v in d.execute('select key,value from metadata')};assert meta['last']==latest
  n=d.execute('select count(*) from bars where session=?',(latest,)).fetchone()[0];d.execute('delete from bars where session=?',(latest,));meta['source_hashes']={k:v for k,v in meta['source_hashes'].items() if not k.startswith('sessions/'+latest+'/')};meta.update(aggregated_rows=meta['aggregated_rows']-n,raw_index_rows=meta['raw_index_rows']-750,sessions=meta['sessions']-1,last=sorted(manifest['sessions'])[-2]);d.executemany('insert or replace into metadata values(?,?)',[(k,json.dumps(v)) for k,v in meta.items()]);d.commit()
 for _ in range(3):
  out.unlink(missing_ok=True);t=time.perf_counter();r=merge(prior,out,ROOT);results.append(time.perf_counter()-t);assert r['added_sessions']==1 and r['rows_added']==n
  t=time.perf_counter();assert merge(prior,out,ROOT)['state']=='unchanged';noop.append(time.perf_counter()-t)
  with connect_ro(base) as a,connect_ro(out) as b:
   for table in ('bars','options'):
    assert a.execute('select * from '+table+' order by 1,2,3,4,5,6').fetchall()==b.execute('select * from '+table+' order by 1,2,3,4,5,6').fetchall()
 print(json.dumps({'replayed_actual_session':latest,'repetitions':3,'rows_added':n,'merge_seconds':results,'median_merge_seconds':statistics.median(results),'noop_seconds':noop,'median_noop_seconds':statistics.median(noop),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'full_bars_options_parity':True,'ai_calls':0,'scope':'actual archived session replay into temporary prior snapshot, not new live upload'}))
