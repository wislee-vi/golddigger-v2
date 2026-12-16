import asyncio,hashlib,json,tempfile,unittest
from datetime import date,datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import mount
from matching import Fill,episodes

d=date(2026,12,11); tick=datetime(2026,12,11,10,0)
def f(side,n,ts=0,k='j',qty=2,order=None):
    return Fill((k,k,'NRML','CE'),tick.replace(minute=ts),side,qty,Decimal('42.1'),str(n),str(n if order is None else order))
class TestPatterns(unittest.TestCase):
    def test_zero_to_zero_partial_and_open(self):
        a=[f('BUY',1),f('BUY',2,1),f('SELL',3,2,qty=4),f('BUY',4,3)]
        e,x=episodes(a,{d})
        self.assertEqual((len(e),len(e[0][-1]),x['open_episode']),(1,3,1))
    def test_unmatched_quarantine(self):
        a=[f('BUY',1),f('SELL',2,1),f('SELL',3,2),f('BUY',4,3)]
        e,x=episodes(a,{d});self.assertEqual((len(e),x['unmatched_contract']),(0,1))
    def test_ambiguity_quarantine(self):
        e,x=episodes([f('BUY',1),f('SELL',2)],{d})
        self.assertEqual((len(e),x['ambiguous_timestamps']),(0,1))
    def test_missing_session_quarantine(self):
        last=date(2026,12,15)
        sell=Fill(('j','j','NRML','CE'),datetime(2026,12,15,10,3),'SELL',2,Decimal('43'),'2','2')
        e,x=episodes([f('BUY',1),sell],{d,last})
        self.assertEqual((len(e),x['archive_gap']),(0,1))
    def test_private_owner_header(self):
        dig=hashlib.sha256(b'owner@example.test').hexdigest()
        self.assertTrue(mount.owner([(b'x-gdv2-owner',b'Owner@Example.TEST')],dig))
        self.assertFalse(mount.owner([(b'x-gdv2-owner',b'other@example.test')],dig))
        self.assertFalse(mount.owner([(b'x-gdv2-owner',b'owner@example.test')]*2,dig))
        self.assertFalse(mount.owner([(b'x-user',b'owner@example.test')],dig))
    def test_replay_no_guessed_copy_or_ids(self):
        with patch('mount.load',return_value=([f('BUY',1),f('SELL',2,1)],{d})):
            p=mount.render({'replay':['1']})
        for t in ('Paper buy intent','Paper sell intent','Not filled','no paper P&amp;L','Broker fill reference'):
            self.assertIn(t,p)
        for t in ('instrument_token','trade_id','order_id','/submit'):
            self.assertNotIn(t,p)
    def test_http_readonly_and_hidden(self):
        async def call(method,verified):
            events=[]
            async def send(e):events.append(e)
            async def receive():return {'type':'http.request','body':b''}
            with patch('mount.owner',return_value=verified),patch('mount.render',return_value='fixture'):
                await mount.app({'type':'http','path':'/','headers':[],'method':method},receive,send)
            return events[0]['status']
        self.assertEqual(asyncio.run(call('POST',True)),405)
        self.assertEqual(asyncio.run(call('GET',False)),403)
        self.assertEqual(asyncio.run(call('GET',True)),200)
