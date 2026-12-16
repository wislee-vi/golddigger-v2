import asyncio,hashlib,hmac,json
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import parse_qs,urlencode
from matching import load,episodes

HOST='wisleetrades.duckdns.org'
BASE=Path(__file__).resolve().parent
BINDING=json.loads((BASE/'owner-binding.json').read_text())
if BINDING['site']!=HOST:raise RuntimeError('wrong owner host')
DIGEST=BINDING['owner_identity_sha256']
if len(DIGEST)!=64 or any(c not in '0123456789abcdef' for c in DIGEST):raise RuntimeError('bad owner binding')
INPUT=Path('/run/gdv2-patterns-input')
def owner(headers,digest=DIGEST):
    # Exclusively reachable by the Nginx worker via a root-owned socket.
    # Nginx drops client headers and supplies this field from its auth subrequest.
    users=[v for k,v in headers if k.lower()==b'x-gdv2-owner']
    if len(users)!=1 or not 1<=len(users[0])<=254:return False
    try:user=users[0].decode('ascii').strip().lower()
    except UnicodeError:return False
    return hmac.compare_digest(hashlib.sha256(user.encode()).hexdigest(),digest)

CSS='''*{box-sizing:border-box}body{margin:0;background:#111927;color:#eef3fb;font:16px/1.5 system-ui,sans-serif}main{max-width:820px;margin:0 auto;padding:26px 16px 60px}a{color:#a7d5ff}h1{font-size:clamp(1.7rem,4vw,2.5rem);line-height:1.15}h2{font-size:1.2rem}section{margin:20px 0;padding:16px;border:1px solid #344659;border-radius:12px;background:#172333}.quiet{color:#bbc9d9}.pill{display:inline-block;margin:4px;padding:4px 10px;border:1px solid #546b81;border-radius:999px}.list li{margin:9px 0}.wrap{overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:8px;text-align:left;border-bottom:1px solid #344659}.accent{color:#92dfd6}'''
def link(q,name):
    return f'<a href="./?{escape(urlencode(q),quote=True)}">{escape(name)}</a>'
def time_text(t):return t.strftime('%d %b %H:%M:%S')
def duration(a,b):
    m=max(0,int((b-a).total_seconds())//60)
    return f'{m//1440}d {m%1440//60}h {m%60}m' if m>=60 else f'{m}m'
def price(p):return f'₹{p:,.2f}'
def shell(content):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>GoldDigger V2 · My Patterns</title><link rel="stylesheet" href="./styles.css"></head>'
            '<body><main><a href="/#brain">‹ GoldDigger V2 desk</a><h1>My trading patterns</h1><p class="accent">Private · Paper replay only · No real orders</p>'+content+'</main></body></html>')
def render(query):
    fills,days=load(INPUT)
    eps,excluded=episodes(fills,days)
    side=query.get('right',['all'])[0]
    if side not in ('CE','PE','all'):side='all'
    subset=[e for e in eps if side=='all' or e[2]==side]
    flags=' '.join(link({'right':v},n) for v,n in [('all','All'),('CE','Calls'),('PE','Puts')])
    intro=(f'<p class="quiet">{len(fills)} saved Kite fills across {len(days)} archived sessions. No new broker requests. Imported records and unmatched or unfinished episodes are not replayed.</p>'
           f'<p>{len(eps)} complete observed episodes · {sum(excluded.values())} excluded cases</p>')
    note=('<section><h2>What this does not prove</h2><p class="quiet">Pairing starts from observed archive activity; it does not verify opening positions at the start of the archive. The sample shows behaviour, not profitability. Copy fills and per-episode costs are unverified, so no paper P&amp;L or returns are scored.</p></section>')
    selected=query.get('replay',[''])[0]
    if selected.isascii() and selected.isdigit() and len(selected)<=5 and 1<=int(selected)<=len(subset):
        a,b,right,refs=subset[int(selected)-1]
        lines=[]
        for f in refs:
            lines.append(f'<tr><td>{escape(time_text(f.at))}</td><td>{"Paper buy intent" if f.side=="BUY" else "Paper sell intent"}</td><td>{f.qty}</td><td>{price(f.price)}</td><td>Not filled</td></tr>')
        return shell(intro+f'<section><h2>Historical replay · {right}</h2><p>Hold: {duration(a,b)}. This is a hypothetical sequence at the original timestamps, not an assessment of what a copy order could have filled at.</p><div class="wrap"><table><thead><tr><th>Time (IST)</th><th>Simulated action</th><th>Original qty</th><th>Broker fill reference</th><th>Paper state</th></tr></thead><tbody>{"".join(lines)}</tbody></table></div><p>{link({"right":side},"Back to episodes")}</p></section>'+note)
    n=len(subset); overnight=sum(a.date()!=b.date() for a,b,_,_ in subset)
    adds=sum(len({r.order for r in refs if r.side=='BUY'})>1 for _,_,_,refs in subset)
    scales=sum(len({r.order for r in refs if r.side=='SELL'})>1 for _,_,_,refs in subset)
    slots=Counter(f'{a.hour:02d}:00' for a,_,_,_ in subset)
    hours=', '.join(f'{t} ({count})' for t,count in sorted(slots.items())) or 'No matched samples'
    ep=[]
    for i,(a,b,right,refs) in enumerate(subset[:100],1):
        ep.append('<li>'+link({'right':side,'replay':i},f'{right} · {time_text(a)} · held {duration(a,b)}')+f' <span class="quiet">· {len(refs)} observed fills</span></li>')
    body=(intro+f'<section><h2>Observed patterns</h2><p>{flags}</p><span class="pill">{n} completed</span><span class="pill">{overnight} overnight</span><span class="pill">{adds} multiple buy orders</span><span class="pill">{scales} multiple sell orders</span><p>Entry-hour buckets (IST): {escape(hours)}</p></section>'
          '<section><h2>Replay a complete episode</h2><p class="quiet">Select an episode to see hypothetical copy actions beside your observed broker fills. No order is sent or simulated as filled.</p>'
          +('<ol class="list">'+''.join(ep)+'</ol>' if ep else '<p>No complete episode in this view.</p>')+'</section>'+note)
    return shell(body)

async def app(scope,receive,send):
    if scope.get('type')!='http':
        if scope.get('type')=='websocket':await send({'type':'websocket.close','code':1008})
        return
    async def reply(code,body,typ=b'text/html; charset=utf-8'):
        data=body.encode()
        await send({'type':'http.response.start','status':code,'headers':[(b'content-type',typ),(b'cache-control',b'no-store, private'),(b'x-content-type-options',b'nosniff'),(b'x-frame-options',b'DENY'),(b'referrer-policy',b'no-referrer'),(b'content-security-policy',b"default-src 'none'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'")]})
        await send({'type':'http.response.body','body':data})
    if not owner(scope.get('headers',())):return await reply(403,'Owner sign-in required',b'text/plain; charset=utf-8')
    if scope.get('method')!='GET':return await reply(405,'Read only',b'text/plain; charset=utf-8')
    path=scope.get('path')
    if path=='/styles.css':return await reply(200,CSS,b'text/css; charset=utf-8')
    if path!='/':return await reply(404,'Not found',b'text/plain; charset=utf-8')
    try:
        qs=scope.get('query_string',b'')
        if len(qs)>180:raise ValueError('query cap')
        q=parse_qs(qs.decode('ascii'),max_num_fields=4)
        if any(len(v)!=1 for v in q.values()):raise ValueError('ambiguous query')
        page=await asyncio.to_thread(render,q)
    except (OSError,ValueError,TypeError,KeyError,ArithmeticError):
        return await reply(503,shell('<p>The saved broker archive could not be verified. No replay is available.</p>'))
    await reply(200,page)
