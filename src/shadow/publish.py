import json, os, tempfile, hashlib, sqlite3
from workflow import assemble, STATE
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
SRC=Path('/run/gdv2-shadow-input/golddigger-v2-shadow.json')
OUT=Path('/var/www/desk-v2/handover/gdv2-shadow/status.json')
ACTIONS={'BUY','WAIT','REJECT','NO_TRADE','EXIT','HOLD','PROTECT','REVIEW'}
def snapshot(raw, now):
    if raw.get('mode')!='SHADOW_READ_ONLY' or not isinstance(raw.get('decisions'),list) or len(raw['decisions'])>1000:
        raise ValueError('snapshot contract')
    at=datetime.fromisoformat(raw['at'])
    if at.utcoffset() is None or (now-at).total_seconds() < -10:
        raise ValueError('invalid timestamp')
    counts=Counter()
    for d in raw['decisions']:
        key=(d.get('type'),d.get('action'))
        if key[0] in ('ENTRY','POSITION') and key[1] in ACTIONS:
            counts[key]+=1
    return {'as_of':at.isoformat(),'market_open':raw.get('market_open') is True,
            'entry_candidates':counts[('ENTRY','BUY')],'entry_checks':sum(n for (t,_),n in counts.items() if t=='ENTRY'),
            'position_checks':sum(n for (t,_),n in counts.items() if t=='POSITION'),'read_only':True}
def publish():
    data=b""
    now=datetime.now(timezone.utc)
    try:
        with SRC.open('rb') as f: data=f.read(524289)
        if len(data)>524288: raise ValueError('snapshot too large')
        out=snapshot(json.loads(data),now)
    except (OSError,KeyError,ValueError,TypeError,AttributeError):
        out={'as_of':None,'read_only':True,'unavailable':True}
    try:
        out=assemble(out,now,STATE/'cycles.sqlite3',hashlib.sha256(data).hexdigest())
    except (OSError,KeyError,ValueError,sqlite3.Error):
        out['workflow']={'mode':'shadow_only','forecast_status':'archive_only','risk':'WAIT',
                         'paper':'not_scored','execution_allowed':False,'audit':'unavailable'}
    fd,tmp=tempfile.mkstemp(prefix='.gdv2-status-',dir=OUT.parent)
    try:
        with os.fdopen(fd,'w') as f:
            f.write(json.dumps(out,allow_nan=False)+'\n')
            f.flush()
            os.fchmod(f.fileno(),0o644)
        os.replace(tmp,OUT)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
if __name__=='__main__':publish()
