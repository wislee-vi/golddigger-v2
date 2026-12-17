"""Deterministic offline daily research merge. No network, AI, trading or model promotion."""
import argparse,fcntl,hashlib,json,os,sqlite3,tempfile,time
from pathlib import Path
from cache import ROOT,WINDOWS,aggregate,validate_ohlc,start,read
from fast_cache import FastCache

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def connect_ro(p):return sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
def merge(base,output,root=ROOT):
    base,output,root=map(Path,(base,output,root)); output.parent.mkdir(parents=True,exist_ok=True)
    if output.resolve()==base.resolve():raise ValueError('base must be immutable')
    with (output.parent/'.merge.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        current=output if output.exists() else base
        manifest,mhash=read(root/'manifest.json'); days=sorted(manifest['sessions'])
        if len(days)!=manifest['count'] or not days:raise ValueError('manifest count')
        with connect_ro(current) as db:
            meta={k:json.loads(v) for k,v in db.execute('SELECT key,value FROM metadata')}
            prev=meta['source_hashes']; expected={}
            for d in days:
                for n in ('nifty','vix'):
                    entry=manifest['sessions'][d]['series'][n]; path=f'sessions/{d}/{n}.json'
                    if entry['path']!=path or entry['rows']!=375:raise ValueError('source contract')
                    expected[path]=entry['sha256']
            if any(expected.get(k)!=v for k,v in prev.items()):raise ValueError('sealed source revision or deletion')
            delta=sorted(set(expected)-set(prev))
            if not delta and output.exists():
                if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('existing database integrity')
                if db.execute('SELECT count(*) FROM bars').fetchone()[0]!=meta['aggregated_rows'] or db.execute('SELECT count(*) FROM options').fetchone()[0]!=meta['option_rows']:raise ValueError('existing database row count')
                return {'state':'unchanged','added_sessions':0,'rows_added':0,'sessions':len(days),'ai_calls':0}
            fd,name=tempfile.mkstemp(prefix='.candidate-',dir=output.parent);os.close(fd);tmp=Path(name)
            try:
                dest=sqlite3.connect(tmp)
                try:
                    db.backup(dest); added=0
                    for path in delta:
                        _,d,file=path.split('/'); n=file[:-5]; doc,_=read(root/path,expected[path]); rows=doc['rows']; st=start(d)
                        if doc.get('series')!=n or doc.get('session')!=d or [r[0] for r in rows]!=list(range(st,st+375*60,60)):raise ValueError('invalid finalized session')
                        for row in rows:validate_ohlc(row[1:])
                        for w in WINDOWS:
                            values=[(n,d,w,*r) for r in aggregate(rows,w)];dest.executemany('INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?)',values);added+=len(values)
                    meta.update(source_hashes=expected,manifest_sha256=mhash,sessions=len(days),first=days[0],last=days[-1],raw_index_rows=len(expected)*375,aggregated_rows=meta['aggregated_rows']+added)
                    dest.executemany('INSERT OR REPLACE INTO metadata VALUES(?,?)',[(k,json.dumps(v,sort_keys=True)) for k,v in meta.items()]);dest.commit()
                    if dest.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('database integrity')
                    if dest.execute('SELECT count(*) FROM bars').fetchone()[0]!=meta['aggregated_rows']:raise ValueError('row count')
                    if dest.execute('SELECT count(*) FROM options').fetchone()[0]!=meta['option_rows']:raise ValueError('option count')
                finally:dest.close()
                if digest(root/'manifest.json')!=mhash:raise ValueError('manifest changed during merge')
                with tmp.open('rb') as f:os.fsync(f.fileno())
                os.chmod(tmp,0o640);os.replace(tmp,output)
                fd=os.open(output.parent,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
                return {'state':'merged','added_sessions':len(delta)//2,'rows_added':added,'sessions':len(days),'ai_calls':0}
            finally:tmp.unlink(missing_ok=True)

def main():
    a=argparse.ArgumentParser();a.add_argument('--base',type=Path,required=True);a.add_argument('--output',type=Path,required=True);a.add_argument('--root',type=Path,default=ROOT);args=a.parse_args();t=time.perf_counter();r=merge(args.base,args.output,args.root);r['seconds']=time.perf_counter()-t;print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
