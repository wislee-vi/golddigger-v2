import json,sqlite3,time,sys,statistics,random
from pathlib import Path
from cache import ROOT,aggregate,query,WINDOWS
p=Path(sys.argv[1]);db=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
m=json.loads((ROOT/'manifest.json').read_bytes()); days=sorted(m['sessions']);rng=random.Random(77); cases=[]
for i in range(400):
 d=rng.choice(days);n=rng.choice(('nifty','vix'));w=rng.choice(WINDOWS);rows=json.loads((ROOT/f'sessions/{d}/{n}.json').read_bytes())['rows'];asof=rows[rng.randrange(375)][0]+60;cases.append((n,d,w,asof))
a=[];b=[]
for repeat in range(3):
 t=time.perf_counter();old=[]
 for n,d,w,asof in cases:
  rows=json.loads((ROOT/f'sessions/{d}/{n}.json').read_bytes())['rows'];old.append([r for r in aggregate(rows,w) if r[1]<=asof])
 a.append(time.perf_counter()-t);t=time.perf_counter();new=[query(db,*x) for x in cases];b.append(time.perf_counter()-t);assert old==new
print(json.dumps(dict(cases=len(cases),repetitions=3,baseline_seconds=a,cache_seconds=b,median_speedup=statistics.median(a)/statistics.median(b),parity=True,scope='JSON parse plus aggregate vs SQLite cached query; not whole QNE speedup',database_bytes=p.stat().st_size)))
