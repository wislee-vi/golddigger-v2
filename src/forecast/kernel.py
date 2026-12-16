import hashlib,json,math,sqlite3
from pathlib import Path
from forward import label,CLASSES
PIN='75bf8bbd24c651f977fea69a9a35564d9e3f6b24f34ff003f4ab06aa03ea5b94'
DB=Path('/var/lib/gdv2-desk-forecast/paired.sqlite3')
def distro(z):
    return [v/sum(z) for v in z]
def predict(w,x):
    standard=[max(-4,min(4,(v-a)/b)) for v,(a,b) in zip(x,w['stats'],strict=True)]
    angle=[math.atan(v)*w['width'] for v in standard]
    votes=[1.,1.,1.]
    for other,y in w['anchors']:
        votes[y]+=math.prod(math.cos(a-b)**2 for a,b in zip(angle,other,strict=True))
    return distro([p**(1/w['temperature']) for p in distro(votes)])
def signature(p):
    r=max(CLASSES,key=p.__getitem__)
    return r if p[r]>=.6 else 'unclear'
def run(bars,start,now,out,stats):
    raw=Path(__file__).with_name('kernel.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError('challenger checksum')
    models=json.loads(raw)
    display={}
    with sqlite3.connect(DB,timeout=2) as db:
        db.execute('CREATE TABLE IF NOT EXISTS paired(id TEXT PRIMARY KEY, day INTEGER, horizon INTEGER, origin INTEGER, target INTEGER, issued INTEGER, price REAL, band REAL, classical TEXT, kernel TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS judged(id TEXT PRIMARY KEY, at INTEGER, actual TEXT, class_ok INTEGER, kernel_ok INTEGER)')
        for table in ('paired','judged'):
            for op in ('UPDATE','DELETE'):
                db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'append-only'); END")
        for k,i,j,base,band,a,b in list(db.execute('SELECT p.id,p.origin,p.target,p.price,p.band,p.classical,p.kernel FROM paired p LEFT JOIN judged o ON p.id=o.id WHERE p.day=? AND o.id IS NULL',(start,))):
            if now<start+(j+1)*60+5 or not all(v in bars for v in range(i,j+1)):continue
            actual=label(bars[j]/base-1,band)
            a,b=json.loads(a),json.loads(b)
            db.execute('INSERT OR IGNORE INTO judged VALUES(?,?,?,?,?)',(k,now,actual,int(max(CLASSES,key=a.__getitem__)==actual),int(max(CLASSES,key=b.__getitem__)==actual)))
        if stats and out['status']=='forecast_available':
            i,sigma,lastfive=stats
            r=[bars[k]/bars[k-1]-1 for k in range(max(0,i-60)+1,i+1)]
            scale=math.sqrt(sum((v-sum(r)/len(r))**2 for v in r)/len(r))
            x=(math.log((sigma+1e-5)/(scale+1e-5)),math.log1p(scale*10000),sum(r[-5:])/(scale+1e-5),i/375)
            for h,f in out['forecasts'].items():
                if h not in models:continue
                j=i+int(h)
                if now>=start+(j+1)*60: continue
                p=dict(zip(CLASSES,predict(models[h],x),strict=True))
                pred_id=f"{start}:{i}:{h}:"+models[h]['fit_sha256']
                db.execute('INSERT OR IGNORE INTO paired VALUES(?,?,?,?,?,?,?,?,?,?)',(pred_id,start,int(h),i,j,now,bars[i],sigma*math.sqrt(int(h)),json.dumps(f['p'],sort_keys=True),json.dumps(p,sort_keys=True)))
                display[h]={'p':p,'view':signature(p),'agrees':signature(p)==f['view']}
        scores={}
        for h,issued,n,a,b in db.execute('SELECT p.horizon,COUNT(*),COUNT(o.id),COALESCE(SUM(class_ok),0),COALESCE(SUM(kernel_ok),0) FROM paired p LEFT JOIN judged o ON p.id=o.id WHERE p.day>=? GROUP BY p.horizon',(start-35*86400,)):
            scores[str(h)]={'issued':issued,'scored':n,'classical_correct':a,'challenger_correct':b}
    return {'method':'quantum_inspired_fidelity_kernel_classical_cpu','display':display,'paired':scores,'execution_allowed':False}
