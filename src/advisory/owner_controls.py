"""Owner-only advisory preferences. No outbound provider or trading transport."""
import asyncio
import json
from urllib.parse import urlsplit
from provider_switch import AdvisorySwitch, PROVIDERS

PAGE = b"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GoldDigger advisory preferences</title><h1>GoldDigger V2 advisory preferences</h1>
<p>Preview only. These switches save preferences. Claude and ChatGPT are not connected, and this page cannot send requests, approve trades or affect orders.</p>
<p><button type="button" id="claude" disabled>Claude</button>
<button type="button" id="chatgpt" disabled>ChatGPT</button></p>
<p role="status" id="info">Loading</p><script src="./controls.js" defer></script></html>"""
SCRIPT = b"""'use strict';
const names={claude:'Claude',chatgpt:'ChatGPT'},buttons={},info=document.querySelector('#info');
let busy=false,live=null;
for(const key of Object.keys(names)){
  buttons[key]=document.getElementById(key);
  buttons[key].addEventListener('click',async()=>{
    if(busy||!live)return;
    const enabled=live[key]!=='available';
    busy=true;render();
    try{
      const response=await fetch('./update',{method:'POST',credentials:'same-origin',
        headers:{'Content-Type':'application/json'},body:JSON.stringify({provider:key,enabled})});
      if(!response.ok)throw new Error('Could not save');
      live=(await response.json()).providers;info.textContent='Preference saved. Provider not connected.';
    }catch(e){live=null;info.textContent='Could not confirm the change. Refresh to check.';}
    finally{busy=false;render();}
  });
}
function render(){for(const key of Object.keys(names)){
  const button=buttons[key],on=live&&live[key]==='available';
  button.disabled=busy||!live;
  button.textContent=names[key]+': '+(live?(on?'Preference on':'Preference off'):'Unavailable');
  button.setAttribute('aria-pressed',String(Boolean(on)));
}}
fetch('./status',{credentials:'same-origin',cache:'no-store'}).then(r=>{
  if(!r.ok)throw new Error();return r.json();
}).then(r=>{live=r.providers;info.textContent='Preferences are independent. Both providers are disconnected.';render();})
.catch(()=>{info.textContent='Owner sign-in required or controls unavailable.';render();});
"""

class Controls:
    def __init__(self, db_path, *, owner_verified, origin):
        parts=urlsplit(origin)
        if parts.scheme!="https" or not parts.netloc or parts.path or parts.query or parts.fragment or parts.username is not None:
            raise ValueError("require an exact HTTPS origin")
        if not callable(owner_verified):
            raise TypeError("trusted owner resolver required")
        self._owner_verified=owner_verified
        self._origin=origin.encode("ascii")
        self._authority=object()
        self._store=AdvisorySwitch(db_path,verify_owner=lambda k:k is self._authority,replay=False)

    async def __call__(self,scope,receive,send):
        if scope.get("type")!="http":
            if scope.get("type")=="websocket":
                await send({"type":"websocket.close","code":1008})
                return
            raise RuntimeError("HTTP mounting only")
        async def reply(code,body,content=b"application/json"):
            data=body if isinstance(body,bytes) else json.dumps(body).encode()
            await send({"type":"http.response.start","status":code,"headers":[
                (b"content-type",content),(b"cache-control",b"no-store"),
                (b"x-content-type-options",b"nosniff"),(b"x-frame-options",b"DENY"),
                (b"content-security-policy",b"default-src 'none'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"),
            ]})
            await send({"type":"http.response.body","body":data})
        try:
            authorized=self._owner_verified(scope) is True
        except Exception:
            authorized=False
        if not authorized:
            return await reply(403,{"error":"owner_sign_in_required"})
        path=scope.get("path","")
        base=scope.get("root_path","").rstrip("/")
        if base and path.startswith(base+"/"):
            path=path[len(base):]
        method=scope.get("method")
        if method=="GET" and path=="/":
            return await reply(200,PAGE,b"text/html; charset=utf-8")
        if method=="GET" and path=="/controls.js":
            return await reply(200,SCRIPT,b"application/javascript; charset=utf-8")
        if method=="GET" and path=="/status":
            return await reply(200,{"providers":await asyncio.to_thread(self._store.status),
                                    "execution_authority":False,"provider_transport_connected":False})
        if method!="POST" or path!="/update":
            return await reply(404,{"error":"not_found"})
        headers=scope.get("headers",[])
        def values(name):return [v for k,v in headers if k.lower()==name]
        if values(b"origin") != [self._origin] or values(b"sec-fetch-site") not in ([],[b"same-origin"]):
            return await reply(403,{"error":"origin_check_failed"})
        ct=values(b"content-type")
        if len(ct)!=1 or ct[0].split(b";",1)[0].strip().lower()!=b"application/json":
            return await reply(415,{"error":"json_required"})
        data=b""
        try:
            async with asyncio.timeout(2):
                while True:
                    request=await receive()
                    if request.get("type")!="http.request":
                        return await reply(400,{"error":"incomplete_request"})
                    data+=request.get("body",b"")
                    if len(data)>512:
                        return await reply(413,{"error":"request_too_large"})
                    if not request.get("more_body",False):break
            update=json.loads(data)
        except (UnicodeError,ValueError,TypeError,TimeoutError):
            return await reply(400,{"error":"invalid_json"})
        if type(update) is not dict or set(update)!={"provider","enabled"} or update["provider"] not in PROVIDERS or type(update["enabled"]) is not bool:
            return await reply(400,{"error":"invalid_switch"})
        await asyncio.to_thread(self._store.set_enabled,self._authority,update["provider"],update["enabled"])
        return await reply(200,{"providers":await asyncio.to_thread(self._store.status),
                                "execution_authority":False,"provider_transport_connected":False})

