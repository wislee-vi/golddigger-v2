import time,random,json,statistics,resource
from shared_features import SharedFeatures,compute
from cache import WINDOWS
c=SharedFeatures();t=time.perf_counter();info=c.refresh();build=time.perf_counter()-t;snap=c.cache.snapshot;r=random.Random(81);cases=[]
for _ in range(400):
 d=r.choice(snap.sessions);n=r.choice(('nifty','vix'));w=r.choice(WINDOWS);ends,rows=snap.groups[n,d,w];cases.append((n,d,w,r.choice(ends)))
a=[];b=[]
for _ in range(3):
 t=time.perf_counter();x=[compute(c.cache.query(*case))[-1] for case in cases];a.append(time.perf_counter()-t);t=time.perf_counter();y=[c.query(*case) for case in cases];b.append(time.perf_counter()-t);assert x==y
print(json.dumps(dict(sessions=info['sessions'],groups=info['feature_groups_added'],records=sum(len(v[1]) for v in c.state[1].values()),build_seconds=build,baseline_seconds=a,cached_seconds=b,median_speedup=statistics.median(a)/statistics.median(b),parity=True,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,ai_calls=0,scope='repeated session-local indicator prefix computation only')))
