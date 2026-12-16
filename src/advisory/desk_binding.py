"""Desk gate binding for the isolated switch candidate; not mounted in production."""
import asyncio
import hashlib
import hmac
import http.client
import re
from owner_controls import Controls

HOST="wisleetrades.duckdns.org"
COOKIE="wislee_gate"
def local_gate(cookie):
    conn=http.client.HTTPConnection("127.0.0.1",8090,timeout=2)
    try:
        conn.request("GET","/gate/check",headers={"X-Gate-Host":HOST,"Cookie":COOKIE+"="+cookie})
        r=conn.getresponse()
        users=[v for k,v in r.getheaders() if k.lower()=="x-gate-user"]
        return users[0] if r.status==204 and len(users)==1 else None
    finally:
        conn.close()

def one_cookie(scope):
    headers=[v for k,v in scope.get("headers",()) if k.lower()==b"cookie"]
    if len(headers)!=1 or len(headers[0])>16384:return None
    try:line=headers[0].decode("ascii")
    except UnicodeError:return None
    entries=[]
    for item in line.split(";"):
        k,seen,v=item.strip().partition("=")
        if k==COOKIE:
            if not seen or not re.fullmatch(r"[A-Za-z0-9_.:\-]{1,4096}",v):return None
            entries.append(v)
    return entries[0] if len(entries)==1 else None

def desk_controls(db_path,*,owner_digest,gate_lookup=local_gate):
    if not isinstance(owner_digest,str) or not re.fullmatch(r"[0-9a-f]{64}",owner_digest):
        raise ValueError("bind the verified desk owner account before startup")
    marker=object()
    context_slot="gdv2.owner.verified.private"
    core=Controls(db_path,owner_verified=lambda scope:scope.get(context_slot) is marker,
                  origin="https://"+HOST)
    async def app(scope,receive,send):
        scope=dict(scope)
        scope.pop(context_slot,None)
        value=one_cookie(scope) if scope.get("type")=="http" else None
        if value is not None:
            try:
                user=await asyncio.to_thread(gate_lookup,value)
                # Gate response is trusted only from the fixed server-to-server endpoint.
                if isinstance(user,str) and hmac.compare_digest(
                        hashlib.sha256(user.strip().lower().encode()).hexdigest(),owner_digest):
                    scope[context_slot]=marker
            except (ValueError,OSError,http.client.HTTPException):
                pass
        await core(scope,receive,send)
    return app

