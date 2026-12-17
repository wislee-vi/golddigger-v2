"""Native typed GD093 inference on NIFTY. Research only, no promotion/authority."""
import argparse,dataclasses,hashlib,json,math,re,statistics
from datetime import datetime,timedelta,timezone
from pathlib import Path
from ml_shadow import REGISTRY
from train import I,H,CUTOFF,model_digest
from cache import start,validate_ohlc
MODELS=('ML01','ML02','ML03','ML04')
ROOT=Path('/var/lib/gdv2-index-replay-cycle')
REF=Path('/var/lib/gdv2-test/093-native/report.json')
PIN='f855320deeaaa9458a04d7754df0104844c5e4560eb2a729c31e3c8c4cb771c4'
def encode(x):
    if type(x) is float and not math.isfinite(x):return 'infinity' if x>0 else '-infinity'
    if isinstance(x,dict):return {k:encode(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return tuple(encode(v) for v in x)
    return x
def freeze_json(blob):
    if isinstance(blob,list):return tuple(freeze_json(x) for x in blob)
    if isinstance(blob,dict):return {k:freeze_json(v) for k,v in blob.items()}
    if blob=='infinity':return float('inf')
    if blob=='-infinity':return float('-inf')
    return blob
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def hashbytes(x):return hashlib.sha256(x).hexdigest()
def digest(x):return hashbytes(canonical(x).encode())
def artifact(p=Path(__file__).with_name('model.json')):
    raw=p.read_bytes()
    if hashbytes(raw)!=PIN:raise ValueError('frozen model checksum mismatch')
    d=json.loads(raw)
    if d['scope']!='retrospective_underlying_only' or d['cutoff']!=CUTOFF or set(d['models'])!=set(MODELS) or d['execution_authority'] is not False:
        raise ValueError('frozen scope mismatch')
    if hashbytes(REF.read_bytes())!=d['approved_training_evidence_sha256']:raise ValueError('training evidence drift')
    mods={}
    for k,x in d['models'].items():
        if x['source_sha256']!=REGISTRY[k].sha256:raise ValueError('model source drift')
        the_class=REGISTRY[k].api.Model
        pair=tuple(the_class(**freeze_json(fit)) for fit in x['fit'])
        if [model_digest(q) for q in pair]!=x['fit_sha256']:raise ValueError('restored fit drift')
        mods[k]=pair
    return d,mods
def typed_inputs(session,prefix):
    if any(len(r)!=5 or type(r[0]) is not int for r in prefix):raise ValueError('invalid candle row')
    begin=start(session);expected=list(range(begin,begin+(I+1)*60,60))
    if [r[0] for r in prefix]!=expected:raise ValueError('incomplete, unordered, or future decision candles')
    for r in prefix:validate_ohlc(r[1:])
    asof=(expected[-1]+60)//60
    closes=[r[-1] for r in prefix[-6:]]
    returns=[x/y-1 for x,y in zip(closes[1:],closes)]
    if not all(math.isfinite(v) for v in returns):raise ValueError('invalid returns')
    p=tuple((asof-5+i,x) for i,x in enumerate(closes))
    q=tuple((asof-4+i,x) for i,x in enumerate(returns))
    return asof,{**{k:REGISTRY[k].api.Snapshot(asof//1440,asof,p) for k in MODELS[:2]},
                 **{k:REGISTRY[k].api.Window(asof,q) for k in MODELS[2:]}}
def result(k,value):
    if isinstance(value,str):
        if value not in ('unknown','up','down','range','yes','no'):raise ValueError('native direction output')
        return {'value':None if value=='unknown' else value,'probability':None,'abstained':value=='unknown'}
    p=value.probability
    if p is not None and (not math.isfinite(p) or not 0<=p<=1):raise ValueError('probability invalid')
    return {'value':'confirmed' if value.confirmed else None,'probability':p,'abstained':not value.confirmed}
def forecast(session,prefix,receipt_epoch,*,backtest_only=True,source_sha256):
    if not isinstance(source_sha256,str) or not re.fullmatch('[0-9a-f]{64}',source_sha256):raise ValueError('source hash format')
    d,mods=artifact()
    if session<=d['calibration_last']:raise ValueError('cannot replay over training or calibration')
    asof,queries=typed_inputs(session,prefix)
    if type(receipt_epoch) is not int or receipt_epoch<asof*60:raise ValueError('future decision features')
    if backtest_only is not True:raise ValueError('prospective publication is not enabled in this candidate')
    out={}
    for k,query in queries.items():
        a,b=(result(k,m.predict(query)) for m in mods[k])
        out[k]={'status':'abstained' if a['abstained'] else 'research_shadow_output','reason':'native calibration or confirmation gate' if a['abstained'] else 'retrospective index only','typed_input_consumed':True,
                'input_sha256':digest(dataclasses.asdict(query)),'source_sha256':REGISTRY[k].sha256,'fit_sha256':d['models'][k]['fit_sha256'],'challenger':a,'baseline':b}
    return {'schema':1,'session':session,'as_of_epoch':asof*60,'outcome_due_epoch':(asof+H)*60,
            'source_sha256':source_sha256,'prefix_sha256':digest(prefix),'model_file_sha256':PIN,'scope':'retrospective_typed_index_only',
            'independent_holdout':False,'execution_authority':False,'production_certified':False,'models':out}
def source(session):
    p=ROOT/'manifest.json'; m=json.loads(p.read_bytes())
    if m.get('mode')!='canonical_index_candle_replay' or m.get('option_quotes') is not False:raise ValueError('market manifest scope')
    if session not in m['sessions']:raise ValueError('unsealed session')
    r=m['sessions'][session]['series']['nifty']; rel=f'sessions/{session}/nifty.json'
    if r['path']!=rel or r['rows']!=375:raise ValueError('sealed manifest metadata')
    f=ROOT/rel; raw=f.read_bytes()
    if f.resolve()!=f or hashbytes(raw)!=r['sha256']:raise ValueError('sealed source mismatch')
    b=json.loads(raw)
    if b.get('series')!='nifty' or b.get('session')!=session or b.get('timestamp_convention')!='bar start epoch seconds' or len(b['rows'])!=375:raise ValueError('sealed content mismatch')
    return b['rows'][:I+1],r['sha256']
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--session',required=True); x=a.parse_args()
    prefix,sha=source(x.session);print(canonical(forecast(x.session,prefix,int(datetime.now(timezone.utc).timestamp()),source_sha256=sha)))
