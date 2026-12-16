import json,math,sqlite3
from pathlib import Path
CLASSES=('up','down','range')
STATE=Path('/var/lib/gdv2-desk-forecast/forward.sqlite3')
def label(delta,band):
    return 'up' if delta>band else 'down' if delta< -band else 'range'
def checkpoint(bars,start,now,output,stats,artifact,ledger=STATE):
    with sqlite3.connect(ledger,timeout=2) as db:
        db.execute('CREATE TABLE IF NOT EXISTS predictions (id TEXT PRIMARY KEY, day INTEGER, horizon INTEGER, issued INTEGER, origin INTEGER, target INTEGER, price REAL, band REAL, baseline TEXT, probs TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS outcomes (id TEXT PRIMARY KEY, scored INTEGER, actual TEXT, model_correct INTEGER, baseline_correct INTEGER)')
        for table in ('predictions','outcomes'):
            for op in ('UPDATE','DELETE'):
                db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'append-only'); END")
        for k,i,j,price,band,base,pj in list(db.execute('SELECT p.id,p.origin,p.target,p.price,p.band,p.baseline,p.probs FROM predictions p LEFT JOIN outcomes o ON p.id=o.id WHERE p.day=? AND o.id IS NULL',(start,))):
            if now<start+(j+1)*60+5 or not all(v in bars for v in range(i,j+1)):continue
            actual=label(bars[j]/price-1,band)
            p=json.loads(pj); winner=max(CLASSES,key=p.__getitem__)
            db.execute('INSERT OR IGNORE INTO outcomes VALUES(?,?,?,?,?)',(k,now,actual,int(winner==actual),int(base==actual)))
        if stats is not None and output['status']=='forecast_available':
            i,sigma,lastfive=stats
            for h,record in output['forecasts'].items():
                n=int(h); j=i+n
                if now>=start+(j+1)*60:continue
                band=sigma*math.sqrt(n)
                k=f"{start}:{i}:{h}:"+artifact['models'][h]['fit_sha256']
                db.execute('INSERT OR IGNORE INTO predictions VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (k,start,n,now,i,j,bars[i],band,label(lastfive,band),json.dumps(record['p'],sort_keys=True,allow_nan=False)))
        return {str(h):{'issued':issued,'scored':n,'model_correct':a,'baseline_correct':b}
          for h,issued,n,a,b in db.execute('SELECT p.horizon,COUNT(*),COUNT(o.id),COALESCE(SUM(model_correct),0),COALESCE(SUM(baseline_correct),0) FROM predictions p LEFT JOIN outcomes o ON p.id=o.id WHERE p.day>=? GROUP BY p.horizon',(start-35*86400,))}
