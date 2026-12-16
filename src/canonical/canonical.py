import csv, hashlib, io, json, math, os, re, stat
from datetime import date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

IST=ZoneInfo('Asia/Kolkata')
REQUIRED=('time','open','high','low','close')
KEEP=1024*1024
NAME=re.compile(r'\d{4}-\d{2}-\d{2}\.csv\Z')
SCOPE='NIFTY regular-session index OHLC; not executable option evidence'
PROV='Wislee Desk closed-minute CSV; original publication and revision times not independently verified'
def blob(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def safe_read(path):
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size>KEEP:
            raise ValueError('not a bounded regular CSV')
        raw=f.read(KEEP+1)
        after=os.fstat(f.fileno())
        if before.st_size!=after.st_size or before.st_mtime_ns!=after.st_mtime_ns or len(raw)!=before.st_size:
            raise ValueError('source changed while reading')
    return raw
def normalize(raw, day, now):
    if not raw.endswith(b'\n'):raise ValueError('incomplete CSV write')
    reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    header=next(reader,[])
    if any(header.count(k)!=1 for k in REQUIRED) or len(set(header))!=len(header):
        raise ValueError('CSV header does not uniquely identify required OHLC columns')
    idx=[header.index(k) for k in REQUIRED]
    start=int(datetime.fromisoformat(f'{day}T09:15:00').replace(tzinfo=IST).timestamp())
    ticks=list(range(start,start+375*60,60))
    allowed=set(ticks); out=[]; last=0
    for line,row in enumerate(reader,2):
        if len(row)!=len(header):raise ValueError(f'CSV width at line {line}')
        stamp,*values=[row[i] for i in idx]
        try:
            t=datetime.strptime(stamp,'%Y-%m-%d %H:%M').replace(tzinfo=IST)
            if t.strftime('%Y-%m-%d %H:%M')!=stamp:raise ValueError()
            k=int(t.timestamp());o,h,l,c=map(float,values)
        except (ValueError,OverflowError):raise ValueError(f'invalid timestamp/OHLC at line {line}') from None
        if k not in allowed or k<=last or k+60>int(now.timestamp()):
            raise ValueError(f'outside session, duplicate, unordered or not closed at line {line}')
        if not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
            raise ValueError(f'invalid OHLC bounds at line {line}')
        out.append([k,o,h,l,c]);last=k
    present={r[0] for r in out}
    missing=[k for k in ticks if k not in present]
    complete=not missing and int(now.timestamp())>=start+375*60+120
    state='finalized' if complete else ('partial' if day==now.date().isoformat() and int(now.timestamp())<start+375*60+120 else 'incomplete_unfinalized')
    return {'schema':1,'series':'nifty','timestamp_convention':'bar start epoch seconds',
      'availability':PROV,'scope':SCOPE,'session':day,'timezone':'Asia/Kolkata','status':state,
      'source':{'file':day+'.csv','sha256':sha(raw),'provenance':PROV,'point_in_time_verified':False},
      'row_count':len(out),'expected_rows':375,'missing_minutes':len(missing),
      'missing_through_latest_observation':sum(k<=last for k in missing),'rows_sha256':sha(blob(out)),'rows':out}
def atomic(target,raw):
    with NamedTemporaryFile(dir=target.parent,prefix='.tmp-',delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(raw);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),0o640)
            f.close()
            os.replace(tmp,target)
            fd=os.open(target.parent,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)
def summary(doc):
    return {k:doc[k] for k in ('status','session','row_count','expected_rows','missing_minutes','missing_through_latest_observation','rows_sha256','source')}
def export(source,state,now):
    now=now.astimezone(IST)
    for n in ('sessions','partial'):
        (state/n).mkdir(mode=0o750,exist_ok=True)
    output={}; names=sorted(source.iterdir(),key=lambda p:p.name)
    same=now.date().isoformat()
    for path in names:
        if not NAME.fullmatch(path.name):continue
        day=path.stem
        try:
            session=date.fromisoformat(day)
            if session.isoformat()!=day or session>now.date():raise ValueError('not an elapsed session date')
            target=state/'sessions'/f'{day}.json'
            provisional=state/'partial'/f'{day}.json'
            if target.exists() and (now.date()-session).days>7:
                sealed=target.read_bytes(); old=json.loads(sealed)
                output[day]=dict(summary(old),archive_sha256=sha(sealed),path=f'sessions/{day}.json')
                continue
            raw=safe_read(path); doc=normalize(raw,day,now)
            rec=summary(doc)
            if target.exists():
                sealed=target.read_bytes(); old=json.loads(sealed)
                if old['source']['sha256']!=doc['source']['sha256']:
                    rec=dict(summary(old),status='sealed_source_revision_not_applied',revised_source_sha256=doc['source']['sha256'],ohlc_changed=doc['rows_sha256']!=old['rows_sha256'])
                rec.update(archive_sha256=sha(sealed),path=f'sessions/{day}.json')
            elif doc['status']=='finalized':
                b=blob(doc);atomic(target,b)
                rec.update(archive_sha256=sha(b),path=f'sessions/{day}.json')
            else:
                b=blob(doc);atomic(provisional,b)
                rec.update(archive_sha256=sha(b),path=f'partial/{day}.json')
            if target.exists():provisional.unlink(missing_ok=True)
        except (OSError,UnicodeError,ValueError,csv.Error) as e:
            rec={'status':'source_not_exported','session':day,'reason':str(e)[:180]}
            if (state/'sessions'/f'{day}.json').exists():rec['sealed_preserved']=True
        output[day]=rec
    today=output.get(same,{'session':same,'status':'no_desk_csv'})
    doc={'schema':1,'series':'nifty','scope':SCOPE,'as_of':now.isoformat(),'today':today,'sessions':output}
    atomic(state/'manifest.json',blob(doc))
    return doc
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser()
    a.add_argument('--source',type=Path,default=Path('/run/gdv2-canonical-input'))
    a.add_argument('--state',type=Path,default=Path('/var/lib/gdv2-canonical-index'))
    args=a.parse_args()
    d=export(args.source,args.state,datetime.now(IST))
    print(json.dumps({'today':d['today'],'session_status':{k:v['status'] for k,v in d['sessions'].items()}},sort_keys=True))
