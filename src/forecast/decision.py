import hashlib,json,math,os,statistics,tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from regimes import select
from patterns import bucket
IST=ZoneInfo('Asia/Kolkata')
PIN='16785e9f40da3ec6d26a35223a420ac916e8ce56a591f951ebed3ea7c0dbed03'
OUT=Path('/var/www/desk-v2/handover/gdv2-decision/status.json')
REASONS=['Candidate contract binding is not verified','Option bid/ask publication time is unavailable','Paper position and risk reconciliation is incomplete']
def pct(v):return round(v*100,4)
def build(output,observed,receipt,library):
    out={'mode':'decision_workspace_only','execution_allowed':False,'built_at':receipt.astimezone(IST).isoformat(),
      'market':{'as_of':None,'regime':'uncertain','features':{}},
      'analogs':{'status':'unavailable','count':0},'scenarios':{'status':'unavailable','option_scenario':'unavailable'},
      'risk':{'state':'WAIT','reasons':REASONS,'native_option_models':'abstain_missing_authenticated_inputs'}}
    if not observed or output.get('status')!='forecast_available' or observed.get('stats') is None:return out
    bars,start=observed['bars'],observed['start'];i=observed['stats'][0]
    closed=start+(i+1)*60
    if not 0<=receipt.timestamp()-closed<=150:return out
    xs=[bars[k] for k in range(i-60,i+1) if k in bars]
    trend=select(xs if len(xs)==61 else ())
    five=bars[i]/bars[i-5]-1
    features={'NIFTY close':round(bars[i],2),'5m change %':pct(five),'contiguous closes':len(xs)}
    if all(k in bars for k in range(i-20,i+1)):
        features['20m change %']=pct(bars[i]/bars[i-20]-1)
        r=[math.log(bars[k]/bars[k-1]) for k in range(i-19,i+1)]
        features['20m efficiency']=round(abs(sum(r))/sum(map(abs,r)),3) if any(r) else 0
    out['market']={'as_of':output['as_of'],'regime':', '.join(trend['regimes']).replace('_',' '),
                  'features':features,'routed_experts':list(trend['experts'])}
    # Match only pre-cutoff completed sessions, once per day; the distance uses features, not outcomes.
    if '15' not in output['forecasts']:return out
    key=bucket(five); byday={}
    for d,m,pre,fut in library[key]:
        if abs(m-i)>45:continue
        dist=(abs(pre-five)+abs(m-i)*.000003,m)
        if d not in byday or dist<byday[d][0]:byday[d]=(dist,fut)
    n=len(byday)
    if n<8:
        out['analogs']={'status':'insufficient','count':n,'sample':'One 15-minute NIFTY outcome per matching session'}
        return out
    y=sorted(v[1] for v in byday.values()); lo,hi=statistics.quantiles(y,n=10,method='inclusive')[0::8]
    out['analogs']={'status':'available','count':n,'sample':'One pre-Nov 25 matched NIFTY session each; similar 5m move and within 45 minutes time of day',
        'horizon_minutes':15,'median_return_pct':pct(statistics.median(y)),
        'up_count':sum(v>0 for v in y),'down_count':sum(v<0 for v in y)}
    ref=bars[i]
    out['scenarios']={'status':'available','reference':round(ref,2),'lower':round(ref*(1+lo),2),'upper':round(ref*(1+hi),2),
       'description':'Middle 80% of matched historical 15-minute NIFTY outcomes mapped onto today’s reference. Not option valuation, a target, or a guaranteed range.',
       'option_scenario':'unavailable'}
    return out
def publish(output,observed,receipt):
    raw=Path(__file__).with_name('analog.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError('historical matches checksum')
    lib=json.loads(raw)
    out=build(output,observed,receipt,lib)
    fd,tmp=tempfile.mkstemp(prefix='.decision-',dir=OUT.parent)
    try:
        with os.fdopen(fd,'w') as f:
            f.write(json.dumps(out,allow_nan=False)+'\n');f.flush();os.fchmod(f.fileno(),0o644)
        os.replace(tmp,OUT)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return out
