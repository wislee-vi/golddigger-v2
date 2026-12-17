import json,time,random,statistics,resource,sqlite3,sys
from pathlib import Path
from fast_cache import FastCache
from cache import ROOT,WINDOWS,aggregate,query
c=FastCache();t=time.perf_counter();info=c.refresh();cold=time.perf_counter()-t;days=c.snapshot.sessions;rng=random.Random(77);cases=[]
for i in range(400):
 d=rng.choice(days);n=rng.choice(('nifty','vix'));w=rng.choice(WINDOWS);rows=json.loads((ROOT/f'sessions/{d}/{n}.json').read_bytes())['rows'];cases.append((n,d,w,rows[rng.randrange(375)][0]+60))
db=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True);a=[];b=[];f=[]
for _ in range(5):
 t=time.perf_counter();old=[]
 for n,d,w,asof in cases:
  rows=json.loads((ROOT/f'sessions/{d}/{n}.json').read_bytes())['rows'];old.append([r for r in aggregate(rows,w) if r[1]<=asof])
 a.append(time.perf_counter()-t);t=time.perf_counter();sql=[query(db,*x) for x in cases];b.append(time.perf_counter()-t);t=time.perf_counter();new=[c.query(*x) for x in cases];f.append(time.perf_counter()-t);assert old==new==sql
print(json.dumps(dict(cases=400,repetitions=5,baseline_seconds=a,sqlite_seconds=b,memory_seconds=f,warm_speedup=statistics.median(a)/statistics.median(f),sqlite_speedup=statistics.median(b)/statistics.median(f),cold_load_seconds=cold,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,sessions=info['sessions'],parity=True,unchanged_refresh=c.refresh(),scope='warm candle queries; not total test runtime')))
