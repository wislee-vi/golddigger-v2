"""Research-only sibling to GD118: dynamic GD083 sealed input -> GD084 -> GD092."""
import argparse,hashlib,json,os,sqlite3,tempfile,time
from datetime import date,datetime
from pathlib import Path
from cache import ROOT,WINDOWS,aggregate,start,validate_ohlc
from partitions import Store
import qne,integrated

def resolve_input(root, requested=None, now=None, expected=None):
    now=int(time.time()) if now is None else now
    mpath=root/'manifest.json'; raw=mpath.read_bytes()
    m=json.loads(raw)
    if m.get('mode')!='canonical_index_candle_replay' or m.get('option_quotes') is not False:raise ValueError('manifest authority or mode')
    all_sessions=m['sessions']
    if not all_sessions or m['count']!=len(all_sessions) or max(all_sessions)!=m['last_finalized']:
        raise ValueError('manifest claimed coverage mismatch')
    if expected is not None and (date.fromisoformat(expected).isoformat()!=expected or m['last_finalized']!=expected):
        raise ValueError('stale or unexpected finalized session')
    day=requested or m['last_finalized']
    if expected is not None and day!=expected:raise ValueError('stale requested session')
    if date.fromisoformat(day).isoformat()!=day or day not in all_sessions:raise ValueError('unknown sealed session')
    asof=start(day)+375*60
    if asof>now:raise ValueError('future session')
    expected=list(range(start(day),asof,60)); result={}
    for name in ('nifty','vix'):
        meta=all_sessions[day]['series'][name]; rel=f'sessions/{day}/{name}.json'; path=root/rel
        if path.resolve()!=path or meta['path']!=rel or meta['rows']!=375:raise ValueError('session lineage')
        b=path.read_bytes()
        if hashlib.sha256(b).hexdigest()!=meta['sha256']:raise ValueError('sealed digest mismatch')
        d=json.loads(b)
        if d.get('series')!=name or d.get('session')!=day or d.get('timestamp_convention')!='bar start epoch seconds':
            raise ValueError('session format')
        rows=d['rows']
        if any(len(r)!=5 or type(r[0]) is not int for r in rows) or [r[0] for r in rows]!=expected:raise ValueError('session clock or missing candle')
        for r in rows:validate_ohlc(r[1:])
        result[name]=(meta['sha256'],rows)
    if mpath.read_bytes()!=raw:raise ValueError('manifest changed during read; rerun')
    return day,asof,result

def exact_frames(day,asof,sources,db,features):
    if db.is_symlink() or features.is_symlink():raise ValueError('persisted stores must not be symlinks')
    if not db.exists() or not features.exists():return None
    ro=lambda p:sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
    from partitions import ENGINE,digest
    with ro(db) as conn,ro(features) as st:
        conn.execute('BEGIN');st.execute('BEGIN')
        missing=False
        for name,(_,rows) in sources.items():
            minute_count=conn.execute('select count(*) from index_bars where series=? and session=? and window=1',(name,day)).fetchone()[0]
            if not minute_count:missing=True;continue
            for w in WINDOWS:
                actual=conn.execute('select start,end,o,h,l,c from index_bars where series=? and session=? and window=? order by start',(name,day,w)).fetchall()
                expected=list(aggregate(rows,w))
                if not actual:missing=True;continue
                if actual!=expected:raise ValueError('persisted source values disagree with sealed canonical rows')
                current=st.execute('select input_hash from latest where series=? and session=? and window=? and engine=?',(name,day,w,ENGINE)).fetchone()
                if current is None:missing=True;continue
                if current!=(digest(actual),):raise ValueError('persisted latest feature pointer disagrees')
        if missing:return None
    return qne.make_view(db,features,day,asof)

def cold_frames(day,asof,sources,out):
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        db=Path(tmp)/'session.sqlite3'; features=Path(tmp)/'partitions.sqlite3'
        with sqlite3.connect(db) as conn:
            conn.execute('create table index_bars(series text, session text, window integer, start integer, end integer, o real,h real,l real,c real,primary key(series,session,window,start))')
            for x,(_,rows) in sources.items():
                for w in WINDOWS:
                    conn.executemany('insert into index_bars values(?,?,?,?,?,?,?,?,?)',((x,day,w,*r) for r in aggregate(rows,w)))
        store=Store(db,features)
        try:store.materialize(day)
        finally:store.close()
        return qne.make_view(db,features,day,asof)

def run(out,requested=None,root=ROOT,verify_cold=False,expected=None):
    out=Path(out)
    day,asof,sources=resolve_input(root,requested,expected=expected)
    code_file=Path(__file__)
    deps={'qne':qne.verify_dependencies(),'integration':integrated.check_sources(),'adapter':hashlib.sha256(code_file.read_bytes()).hexdigest()}
    actual=integrated.actual()
    evidence={n:v[0] for n,v in sources.items()}
    begin=time.perf_counter()
    q=exact_frames(day,asof,sources,qne.DB,qne.FEATURES)
    origin='persisted'
    if q is None:
        q=cold_frames(day,asof,sources,out)
        origin='isolated_fallback_missing_partitions'
    elif verify_cold and q!=cold_frames(day,asof,sources,out):
        raise ValueError('independent cold recompute diverges')
    if q['missing'] or len(q['frames'])!=2*len(WINDOWS):raise ValueError('incomplete causal feature view')
    build=integrated.sha(deps)
    key=integrated.sha([day,evidence,q['view_sha256'],build,actual])
    journal=qne.ProtectedJournal(out/'daily.sqlite3',max_events=100000)
    try:
        # Replay clock only. It is not the broker or exchange delivery timestamp.
        result=qne.cycle(journal,q,asof,build)
    finally:journal.close()
    decision=integrated.gate(actual['provider'],'retrospective_only','unverified','unverified','absent')
    if decision['action']!='WAIT' or decision['execution_authority'] or result['native_interfaces']!=12 or result['native_abstentions']!=12:
        raise ValueError('research authority violation')
    result.pop('committed')
    record={'key':key,'session':day,'scope':'retrospective_daily_index_only','source_sha256':evidence,'clock':'session close replay only; not authenticated provider receipt','view_sha256':q['view_sha256'],'aligned_closed_index_rows':sum(len(v[1]) for v in sources.values()),'partitions':len(q['frames']),'native_cycle':result,'decision':decision,'typed_queries_eligible':0,'native_predictions':0,'production_certified':False}
    path=out/(key+'.json')
    if path.exists():
        if json.loads(path.read_text())!=record:raise ValueError('persisted handoff drift')
    else:qne.atomic(path,record)
    return {'record':record,'feature_origin':origin,'cold_parity_verified':verify_cold and origin=='persisted','seconds':time.perf_counter()-begin}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('--session');ap.add_argument('--verify-cold',action='store_true');ap.add_argument('--expected-session');a=ap.parse_args()
    print(json.dumps(run(a.out,a.session,verify_cold=a.verify_cold,expected=a.expected_session),sort_keys=True))
