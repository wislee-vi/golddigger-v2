import unittest
from dataclasses import replace
from decimal import Decimal
from synthetic_lifecycle import setup,run,bars,S,T,M
from core.contracts import Status
from execution import replay

class Lifecycle(unittest.TestCase):
    def test_end_to_end(self):
        x=run()
        self.assertEqual(x['quantity'],400)
        self.assertEqual(x['entry'],100.5)
        self.assertEqual(x['exit'],149.25)
        self.assertEqual(Decimal(x['gross']),Decimal(19500))
        self.assertEqual(Decimal(x['fees']),Decimal(100))
        self.assertEqual(Decimal(x['net']),Decimal(19400))
        self.assertEqual(x['equity'],'119400')
        self.assertTrue(x['reconciled'])
        self.assertFalse(any(x[k] for k in ('executable_market_fill','paper_fill_authority','real_order_authority','production_certified')))
    def test_missing_and_stale(self):
        for e in (None,False):
            b,p,v=setup(); d,plan,_=b.decide(p,None if e is None else replace(v,fresh=False),S)
            self.assertFalse(d.approved); self.assertIsNone(plan)
            self.assertEqual(replay(p,d,bars()).events,())
    def test_missing_first_bar(self):
        b,p,v=setup(); d,_,_=b.decide(p,v,S)
        out=replay(p,d,[]); self.assertIsNone(out.net); self.assertFalse(out.events)
    def test_missing_exit_unresolved(self):
        b,p,v=setup(); d,_,_=b.decide(p,v,S)
        out=replay(p,d,bars()[:1]); self.assertTrue(out.blocks_entry); self.assertIsNone(out.net)
        self.assertEqual(out.states[-1].status,Status.UNRESOLVED)
    def test_duplicate(self):
        b,p,v=setup(); d,_,_=b.decide(p,v,S); out=replay(p,d,bars())
        self.assertFalse(b.decide(p,v,S)[0].approved)
        b.fill(out.events[0])
        with self.assertRaises(ValueError):b.fill(out.events[0])
        b.fill(out.events[1])
        with self.assertRaises(ValueError):b.fill(out.events[1])
    def test_wrong_contract(self):
        b,p,v=setup(); d,_,_=b.decide(p,v,S)
        bs=bars(); bs[0]=replace(bs[0],instrument=replace(p.instrument,strike=25100))
        self.assertFalse(replay(p,d,bs).events)
    def test_insufficient_depth(self):
        b,p,v=setup(); d,_,_=b.decide(p,v,S)
        bs=bars(); bs[0]=replace(bs[0],open_units=50)
        self.assertFalse(replay(p,d,bs).events)
    def test_same_bar_stop_first(self):
        b,p,v=setup(); d,_,_=b.decide(p,v,S)
        bs=bars(); bs[1]=replace(bs[1],low=85)
        out=replay(p,d,bs); self.assertEqual(out.reason,'stop'); self.assertTrue(out.ambiguous)
        b.fill(out.events[0]); _,net,_=b.fill(out.events[1]); self.assertEqual(Decimal(str(float(net))),out.net)
