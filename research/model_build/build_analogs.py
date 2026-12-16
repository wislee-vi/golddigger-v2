"""Build the CPU decision workspace's retrospective NIFTY analogue reference."""
import hashlib,json,sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from patterns import bucket, experiences
raw=Path(sys.argv[1]).read_bytes()
if hashlib.sha256(raw).hexdigest()!='bb3ffdc0e4dd7e21f5aa12a5cc38c35858117cdb5c48ca2dc9c6893c5334acb9':
    raise ValueError('snapshot mismatch')
g=defaultdict(list)
for e in experiences(json.loads(raw)['rows']):
    if e['session'] >= '2026-11-25' or e['horizon'] != 15:
        continue
    t=datetime.fromtimestamp(e['feature_asof'],ZoneInfo('Asia/Kolkata'))
    minute=t.hour*60+t.minute-556
    g[bucket(e['past_return'])].append([e['session'],minute,e['past_return'],e['future_return']])
Path(sys.argv[2]).write_text(json.dumps([g[k] for k in range(6)],allow_nan=False)+'\n')
