"""Bounded deterministic research backfill. No execution or promotion authority."""
import argparse,fcntl,json,resource,shutil,time,sys
from pathlib import Path
from cycle import run,atomic,verify,V
DB=Path('/var/lib/gdv2-test/083-canonical/history.sqlite3')
FEATURES=Path('/var/lib/gdv2-test/084-features/features.sqlite3')
OUT=Path('/var/lib/gdv2-test/085-integration')
DEPS=('085r1-persistent-integration','083-canonical-daily-increment','084-persistent-feature-partitions','081-shared-causal-indicators','082r2-historical-normalization','077-sorted-research-cache','078-incremental-memory-cache','059-regime-router','080-local-testing-machine')
def drive(step,publish,guard=lambda:None,max_batches=1000,batch=32):
 if not 1<=batch<=32 or not 1<=max_batches<=1000:raise ValueError('invalid work bound')
 last=None;start=time.monotonic()
 try:
  for i in range(max_batches):
   guard();r=step(batch);n=r['sessions_remaining'];done=r['sessions_completed']
   if r['status']!='research_checks_passed' or r['release_certified'] or n<0:raise ValueError('invalid batch result')
   if last is not None and n>=last:raise RuntimeError('backfill stalled')
   last=n;state={'status':'complete' if n==0 else 'running','batches':i+1,'completed':done,'remaining':n,'seconds':time.monotonic()-start,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'ai_calls':0,'release_certified':False};publish(state)
   if n==0:return state
  state['status']='paused_batch_limit';publish(state);return state
 except BaseException as e:
  publish({'status':'failed','error':str(e),'last_remaining':last,'release_certified':False});raise

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--max-batches',type=int,default=1000);ap.add_argument('--batch',type=int,default=32);a=ap.parse_args()
 with (OUT/'backfill.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  for d in DEPS:verify(V/d)
  def guard():
   if shutil.disk_usage(OUT).free<2*1024**3:raise RuntimeError('disk reserve reached')
  def publish(s):atomic(OUT/'backfill-status.json',s);print(json.dumps(s),flush=True)
  drive(lambda b:run(DB,FEATURES,OUT,batch=b),publish,guard,a.max_batches,a.batch)
if __name__=='__main__':main()
