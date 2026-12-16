import asyncio,hashlib,json,tempfile,unittest
from pathlib import Path
from desk_binding import desk_controls, HOST

class Desk(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.calls=[]
    self.app=desk_controls(Path(self.tmp.name)/"s.db",
                           owner_digest=hashlib.sha256(b"owner@example.test").hexdigest(),
                           gate_lookup=self.gate)
 def gate(self,v):
    self.calls.append(v)
    if v=="OWNER_FIXTURE":return "Owner@Example.Test"
    if v=="OTHER_ADMIN":return "admin@example.test"
    if v=="OFFLINE":raise OSError("fixture outage")
    return None
 def req(self,cookie=(),method="GET",path="/status",payload=None,extras=()):
    async def run():
        events=[]
        scope={"type":"http","method":method,"path":path,"headers":[
            (b"origin",("https://"+HOST).encode()),(b"content-type",b"application/json"),
            *((b"cookie",x) for x in cookie),*extras]}
        async def receive():return {"type":"http.request","body":json.dumps(payload).encode()}
        async def send(ev):events.append(ev)
        await self.app(scope,receive,send)
        return events[0]["status"],json.loads(events[1]["body"])
    return asyncio.run(run())
 def test_missing_and_client_identity_denied(self):
    self.assertEqual(self.req(extras=((b"x-gate-user",b"owner@example.test"),))[0],403)
    self.assertEqual(self.calls,[])
 def test_non_owner_admin_and_gate_failure_denied(self):
    for value in (b"OTHER_ADMIN",b"OFFLINE",b"invalid"):
        self.assertEqual(self.req((b"wislee_gate="+value,))[0],403)
 def test_ambiguous_cookies_are_not_forwarded(self):
    for v in ((b"wislee_gate=OWNER_FIXTURE; wislee_gate=OTHER_ADMIN",),(b"wislee_gate=OWNER_FIXTURE",b"guard=2")):
        self.assertEqual(self.req(v)[0],403)
    self.assertEqual(self.calls,[])
 def test_verified_owner_updates_one_provider_only(self):
    v=(b"other_cookie=ignored; wislee_gate=OWNER_FIXTURE",)
    self.assertEqual(self.req(v)[0],200)
    status,body=self.req(v,"POST","/update",{"provider":"claude","enabled":True})
    self.assertEqual(status,200)
    self.assertEqual(body["providers"],{"claude":"available","chatgpt":"unavailable"})
    self.assertEqual(self.calls,["OWNER_FIXTURE","OWNER_FIXTURE"])

