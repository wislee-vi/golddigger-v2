import sqlite3,json,hashlib,sys,time
from pathlib import Path
from cycle import required,ro,ENGINE,digest,atomic
D=Path('/var/lib/gdv2-test/083-canonical/history.sqlite3');F=Path('/var/lib/gdv2-test/084-features/features.sqlite3');C=Path('/var/lib/gdv2-test/085-integration/checkpoint.json')
def audit(db,features,checkpoint):
 t=time.monotonic(); cp=json.loads(checkpoint.read_text());assert cp['engine']==ENGINE
 with ro(db) as c,ro(features) as f:
  days={r[0] for r in c.execute('select session from coverage')};assert days==set(cp['done']);count=records=0
  for d in sorted(days):
   req=required(db,d);assert digest(req)==cp['done'][d],d
   for n,w,h in req:
    row=f.execute('select p.output_hash,p.payload from latest l join partitions p using(series,session,window,engine,input_hash) where l.series=? and l.session=? and l.window=? and l.engine=? and l.input_hash=?',(n,d,w,ENGINE,h)).fetchone();assert row and hashlib.sha256(row[1].encode()).hexdigest()==row[0],(n,d,w)
    doc=json.loads(row[1]);records+=len(doc['features']);count+=1
  assert count==f.execute('select count(*) from latest where engine=?',(ENGINE,)).fetchone()[0]
 return dict(sessions=len(days),partitions=count,records=records,seconds=time.monotonic()-t,execution_authority=False,release_certified=False)
if __name__=='__main__':
 r=audit(D,F,C);atomic(Path(sys.argv[1]),r);print(json.dumps(r))
