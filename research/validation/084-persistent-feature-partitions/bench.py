import sys,time,json,statistics,sqlite3,resource
from partitions import Store
from cache import start,WINDOWS
from shared_features import compute
s=Store(sys.argv[1],sys.argv[2]);d='2026-12-16';t=time.perf_counter();a=s.materialize(d);a['cold_seconds']=time.perf_counter()-t;s.close();s=Store(sys.argv[1],sys.argv[2]);t=time.perf_counter();b=s.materialize(d);a['repeat_seconds']=time.perf_counter()-t;a['repeat']=b
c=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True);cases=[(n,w,start(d)+i*60) for n in ('nifty','vix') for w in WINDOWS for i in (60,120,180,240,300,375) if i>=w];baseline=[];cached=[]
for _ in range(3):
 t=time.perf_counter();x=[]
 for n,w,asof in cases:
  rows=c.execute('select start,end,o,h,l,c from index_bars where series=? and session=? and window=? and end<=? order by start',(n,d,w,asof)).fetchall();x.append(compute(rows)[-1]._asdict())
 baseline.append(time.perf_counter()-t);t=time.perf_counter();y=[s.query(n,d,w,asof)['feature'] for n,w,asof in cases];cached.append(time.perf_counter()-t);assert json.dumps(x)==json.dumps(y)
a.update(cases=len(cases),baseline_seconds=baseline,cached_seconds=cached,median_speedup=statistics.median(baseline)/statistics.median(cached),parity=True,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);print(json.dumps(a));s.close();c.close()
