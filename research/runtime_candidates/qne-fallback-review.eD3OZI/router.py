"""All-ML offline research coordinator. Read receipts or commit a complete 12-model batch."""
import argparse,dataclasses,datetime as dt,hashlib,json,math,os,sqlite3,tempfile
from pathlib import Path
from ml_shadow import REGISTRY,freeze
from cycles import commit_cycle
from neural_fabric import Event
from native_handoff import ProtectedJournal
MODE={'fixture':'synthetic','index':'retrospective'}
BLOCKS={
 'ML05':'requires authenticated entry candidate and reconciled matured entry outcome',
 'ML06':'requires authenticated eligible exact contracts and executable contemporaneous depth',
 'ML07':'requires authenticated same-contract depth and matured executable premium labels',
 'ML08':'requires authenticated held-contract path and realized giveback labels',
 'ML09':'requires reconciled entry-to-exit durations with censoring',
 'ML10':'requires reconciled trades and independently reviewed mistake labels',
 'ML11':'requires matched frozen native predictions and mature labels, not desk proxies',
 'ML12':'requires accepted model baseline, outcome-linked drift and independent review',
}
def pack(x):
    def default(y):
        if isinstance(y,dt.datetime):return y.isoformat()
        if dataclasses.is_dataclass(y):return dataclasses.asdict(y)
        raise TypeError('invalid receipt type')
    return json.dumps(x,default=default,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(pack(x).encode()).hexdigest()
def atomic(path,body):
    body=pack(body)
    if path.exists():
        if path.read_text()!=body:raise ValueError('conflicting published receipt')
        return
    fd,t=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f:f.write(body);f.flush();os.fsync(f.fileno())
        try:os.link(t,path)
        except FileExistsError:
            if path.read_text()!=body:raise ValueError('conflicting published receipt')
        fd=os.open(path.parent,os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:os.unlink(t)
def ishash(v):return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)
def fixture_rows():
    from test_ml_shadow import fixture
    dev,q=fixture()
    results=freeze(dev).evaluate(q)
    return {k:{'typed_input_consumed':True,'status':'abstained' if r.abstained else 'research_output',
        'reason':r.reason,'input_sha256':digest(q[k]),'fit_sha256':r.fit_sha256,
        'challenger':r.challenger,'baseline':r.baseline} for k,r in results.items()}
def historical_rows(report):
    if (report.get('scope')!='retrospective_typed_index_only' or report.get('independent_holdout') is not False
        or report.get('production_certified') is not False or report.get('execution_authority') is not False):
        raise ValueError('directional report authority invalid')
    rows=report.get('models')
    if not isinstance(rows,dict) or set(rows)!={f'ML{i:02}' for i in range(1,5)}:raise ValueError('directional inventory')
    out={}
    for k,r in rows.items():
        if (r.get('typed_input_consumed') is not True or not ishash(r.get('input_sha256')) or
            r.get('source_sha256')!=REGISTRY[k].sha256 or not all(ishash(h) for h in r.get('fit_sha256',[])) or
            len(r.get('fit_sha256',[]))!=2 or r.get('status') not in ('abstained','research_shadow_output')):raise ValueError('directional input missing')
        if not all(n in r for n in ('status','reason','fit_sha256','challenger','baseline')):raise ValueError('directional receipt incomplete')
        out[k]={n:r[n] for n in ('status','reason','input_sha256','fit_sha256','typed_input_consumed','challenger','baseline')}
    for k,reason in BLOCKS.items():out[k]={'typed_input_consumed':False,'status':'blocked_evidence','reason':reason,'input_sha256':None,'fit_sha256':None,'challenger':None,'baseline':None}
    return out
def publish(out,mode,source):
    if mode=='fixture':
        rows=fixture_rows()
    else:
        daily=source['daily']; direction=source['direction']
        if (daily.get('scope')!='retrospective_daily_index_only' or direction.get('session')!=daily.get('session')
            or source.get('session')!=daily.get('session') or daily.get('source_sha256',{}).get('nifty')!=direction.get('source_sha256')
            or daily.get('decision',{}).get('execution_authority') is not False or daily.get('decision',{}).get('action')!='WAIT'
            or daily.get('production_certified') is not False or not ishash(daily.get('view_sha256')) or not ishash(direction.get('prefix_sha256'))):
            raise ValueError('daily envelope mismatch')
        rows=historical_rows(direction)
        fallback=source.get('fallback')
        if (not isinstance(fallback,dict) or fallback.get('scope')!='retrospective_index_probability_baseline'
            or fallback.get('execution_authority') is not False or fallback.get('production_certified') is not False
            or any(fallback.get(n)!=direction.get(n) for n in ('source_sha256','prefix_sha256','as_of_epoch','outcome_due_epoch','session'))
            or set(fallback.get('models',{}))!={'ML01','ML02','ML03','ML04'} or not ishash(fallback.get('fit_sha256'))):
            raise ValueError('fallback mixed or unauthorized evidence')
        m=fallback['models'];p=m['ML01']['classes']
        valid=lambda v:type(v) in (int,float) and math.isfinite(v) and 0<=v<=1
        if (set(p)!={'up','down','range'} or not all(valid(v) for v in p.values()) or not math.isclose(sum(p.values()),1)
            or m['ML02']['probability']!=p['up'] or m['ML03']['probability']!=p['down']
            or type(m['ML04']['eligible_setup']) is not bool
            or m['ML04']['probability']!=(p['up'] if m['ML04']['eligible_setup'] else 0)):
            raise ValueError('incoherent fallback probabilities')
        for k in m:
            rows[k]['research_reference']={'output':m[k],'method':fallback['method'],'fit_sha256':fallback['fit_sha256'],'scope':'research_only_not_native','execution_authority':False}
            rows[k]['display_status']='research_baseline_available' if rows[k]['status']=='abstained' else 'native_research_output'

        opts=source['option_gate']
        if set(opts.get('models',{}))!={'ML05','ML06','ML07','ML08'} or opts.get('execution_authority') is not False or opts.get('status')!='WAIT':
            raise ValueError('option gate mismatch')
        for k,v in opts['models'].items():
            if v.get('status')!='abstained' or v.get('forecast') is not None or v.get('independently_verified') is not False:
                raise ValueError('unverified option outputs')
            rows[k]['evidence_result']=v['reason']
            rows[k]['display_status']='waiting_for_verified_input'
            rows[k]['alternate_input']='Kite dated exact-contract quote packet and depth; regular-session validation required'
            rows[k]['evidence_sha256']=digest(opts)
        other=source.get('learning_gate')
        if other is None:raise ValueError('learning gate missing')
        if other is not None:
            if set(other.get('models',{}))!={'ML09','ML10','ML11','ML12'} or other.get('execution_authority') is not False:raise ValueError('learning gate mismatch')
            for k,v in other['models'].items():
                if (v.get('abstained') is not True or v.get('typed_model_input_consumed') is not False or v.get('challenger') is not None or v.get('source_sha256')!=REGISTRY[k].sha256 or v.get('view_sha256')!=daily['view_sha256'] or v.get('session')!=source['session']):
                    raise ValueError('unverified learning outputs')
                rows[k]['evidence_result']=v['reason']
                rows[k]['display_status']='waiting_for_verified_input'
                rows[k]['evidence_sha256']=digest(other)
        descriptive=source['descriptive']
        if (descriptive.get('production_certified') is not False or descriptive.get('execution_authority') is not False
            or descriptive.get('training_or_policy_applied') is not False
            or set(descriptive.get('models',{}))!={'ML09','ML10','ML11','ML12'}
            or any(v.get('eligible_training_rows')!=0 for v in descriptive['models'].values())):
            raise ValueError('invalid descriptive scope')
        for k,row in descriptive['models'].items():
            e=descriptive['evidence']['closed_episodes' if k in ('ML09','ML10') else 'paired_confidence']
            keys=('closed_observed_episodes','supported_duration_range_episodes','distinct_utc_entry_days_with_bounded_duration','independent_adjudicated_outcomes') if k in ('ML09','ML10') else ('both_outcomes_matured','behaviour_rows_after_dedup','eligible_training_rows')
            rows[k]['descriptive_only']={n:e[n] for n in keys}
            rows[k]['descriptive_blocker']=row['reason']

    if set(rows)!=set(REGISTRY):raise ValueError('model coverage mismatch')
    rows=json.loads(pack(rows))
    if mode=='fixture':
        at='2025-01-01T00:00:00+00:00'
    else:
        day=dt.date.fromisoformat(source['session'])
        local=dt.timezone(dt.timedelta(hours=5,minutes=30))
        asof=int(dt.datetime.combine(day,dt.time(10,16),local).timestamp())
        if direction['as_of_epoch']!=asof or direction['outcome_due_epoch']!=asof+1200 or asof>dt.datetime.now(dt.timezone.utc).timestamp():
            raise ValueError('directional decision clock')
        # Effective replay clock, never an assertion of real-time receipt.
        at=dt.datetime.fromtimestamp(asof,dt.timezone.utc).isoformat()
    source_hash=digest(source)
    cid='typed-'+mode+'-'+digest([source_hash,rows,hashlib.sha256(Path(__file__).read_bytes()).hexdigest()])[:44]
    common={'source_sha256':source_hash,'scope':MODE[mode],'shadow_only':True,'decision_authority':False,'execution_authority':False,'production_certified':False,'receipt_clock':'fixture_or_effective_replay_time'}
    events=[Event(cid+':'+k,'intelligence','ml_shadow',at,at,REGISTRY[k].sha256,MODE[mode],dict(common,model_id=k,**v)) for k,v in rows.items()]
    j=ProtectedJournal(out/(mode+'.sqlite3'))
    try:commit_cycle(j,cid,events)
    finally:j.close()
    summary=dict(common,action='WAIT',cycle_id=cid,session=source.get('session'),typed_inputs=sum(v['typed_input_consumed'] for v in rows.values()),models=rows)
    atomic(out/(cid+'.json'),summary)
    return summary
def readback(out,mode,cid):
    if not cid.startswith('typed-'+mode+'-') or len(cid)>100 or not all(c.isalnum() or c=='-' for c in cid):raise ValueError('cycle ID')
    p=out/(cid+'.json');s=json.loads(p.read_bytes())
    if s['cycle_id']!=cid or s['scope']!=MODE[mode] or s['execution_authority'] is not False or set(s['models'])!=set(REGISTRY):raise ValueError('receipt integrity')
    with sqlite3.connect((out/(mode+'.sqlite3')).resolve().as_uri()+'?mode=ro',uri=True) as c:
        if c.execute('pragma quick_check').fetchone()!=('ok',):raise ValueError('journal integrity')
        for k,v in s['models'].items():
            row=c.execute('select body,digest from events where id=?',(cid+':'+k,)).fetchone()
            if not row or hashlib.sha256(row[0].encode()).hexdigest()!=row[1]:raise ValueError('missing journal event')
            src=json.loads(row[0]);body=src['payload']
            if body['model_id']!=k or body['source_sha256']!=s['source_sha256'] or body['execution_authority'] is not False or any(body[n]!=x for n,x in v.items()):raise ValueError('receipt differs from journal')
    return s
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('mode',choices=MODE);p.add_argument('--source',type=Path);p.add_argument('--readback');a=p.parse_args()
    if a.readback:r=readback(a.out,a.mode,a.readback)
    else:
        if a.mode=='fixture':
            if a.source:raise ValueError('fixture cannot take market evidence')
            source={'synthetic_only':True}
        else:
            if not a.source:raise ValueError('require sealed directional receipt')
            source=json.loads(a.source.read_bytes())
        r=publish(a.out,a.mode,source)
    print(pack(r))
