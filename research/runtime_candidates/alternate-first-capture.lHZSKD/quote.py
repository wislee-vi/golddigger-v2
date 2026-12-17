import argparse
from datetime import datetime,time
from pathlib import Path
import sqlite3,sys
from urllib.parse import urlsplit
from capture import IST
import kite_feed
import capture_once
p=argparse.ArgumentParser();p.add_argument('state');p.add_argument('mode',choices=('capture','verify'));a=p.parse_args()
t=datetime.now(IST); state=Path(a.state)
if a.mode=='verify':
 print('quote collector loads; session_available='+str(kite_feed.feed().available()).lower())
 sys.exit(0)
if t.date().isoformat()!='2026-12-17' or not time(9,25)<=t.time()<time(11,15):
 raise SystemExit('outside the approved one-shot quote window')
db=state/'quotes.sqlite3'
if db.exists():
 with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:
  if c.execute("select count(*) from sqlite_master where type='table' and name='receipts'").fetchone()[0] and c.execute('select count(*) from receipts').fetchone()[0]:
   print('quote probe already recorded');sys.exit(0)
kite_feed.CACHE=str(state)
f=kite_feed.feed()
f.s.trust_env=False
get=f.s.get
def limited(url,*args,**kwargs):
 p=urlsplit(url)
 if p.scheme!='https' or p.netloc!='api.kite.trade' or p.path not in ('/quote','/instruments') or p.query or p.fragment:
  raise ValueError('not an approved market data read')
 kwargs['allow_redirects']=False
 response=get(url,*args,**kwargs)
 if response.is_redirect:raise ValueError('market data redirect refused')
 return response
f.s.get=limited
sys.argv=[sys.argv[0],'NFO:NIFTY26D2225500CE',str(state)]
capture_once.main()
