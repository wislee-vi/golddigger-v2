import hashlib, json, sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

STATE=Path('/var/lib/gdv2-desk-shadow-view')
REPORT=Path('/srv/gdv2-desk-shadow-view/historical-report.json')
EXPECTED='8119b27e2d5f808d86dec7eb33b086bbffd99de812613b8590a412c06dc4fe70'
IST=ZoneInfo('Asia/Kolkata')
def history():
    raw=REPORT.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=EXPECTED: raise ValueError('historical manifest changed')
    r=json.loads(raw)
    if r['scope']!='historical_research_only' or r['execution_allowed'] is not False or r['option_pnl'] is not None:
        raise ValueError('invalid historical evidence tier')
    return {'sessions':r['development_sessions'],'horizons':len(r['scores'])}
def assemble(s, now, ledger, source_sha):
    r=dict(s,workflow={'mode':'shadow_only','forecast_status':'archive_only','risk':'WAIT',
            'reason':'No executable option quote evidence','paper':'not_scored','execution_allowed':False,'audit':'no_fresh_cycle'})
    block=r['workflow']
    try:
        block['historical']=history()
    except (OSError,KeyError,ValueError):
        block['historical']=None
    if not s.get('as_of') or s.get('market_open') is not True or s.get('read_only') is not True:
        return r
    at=datetime.fromisoformat(s['as_of']).astimezone(IST)
    if not -10 <= (now-at).total_seconds() <= 90:
        return r
    day=at.date().isoformat()
    minute=at.replace(second=0,microsecond=0).isoformat()
    record=dict(source_at=s['as_of'],source_sha256=source_sha,entry_checks=s['entry_checks'],
                entry_candidates=s['entry_candidates'],position_checks=s['position_checks'],
                forecast_status='archive_only',risk='WAIT',paper='not_scored',execution_allowed=False)
    payload=json.dumps(record,separators=(',',':'),sort_keys=True,allow_nan=False)
    with sqlite3.connect(ledger,timeout=2) as db:
        db.execute('CREATE TABLE IF NOT EXISTS cycles(day TEXT NOT NULL, minute TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        db.execute("CREATE TRIGGER IF NOT EXISTS cycles_no_update BEFORE UPDATE ON cycles BEGIN SELECT RAISE(ABORT,'append-only'); END")
        db.execute("CREATE TRIGGER IF NOT EXISTS cycles_no_delete BEFORE DELETE ON cycles BEGIN SELECT RAISE(ABORT,'append-only'); END")
        db.execute('INSERT INTO cycles VALUES(?,?,?) ON CONFLICT(minute) DO NOTHING',(day,minute,payload))
        block['audit']='recorded'
        block['logged_cycles_today']=db.execute('SELECT COUNT(*) FROM cycles WHERE day=?',(day,)).fetchone()[0]
    return r
