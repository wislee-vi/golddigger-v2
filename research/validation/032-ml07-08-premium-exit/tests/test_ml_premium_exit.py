import unittest
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from math import isfinite
from ml_premium_exit import Contract, Snapshot, Label, fit, evaluate
from ml_premium_exit.models import _ordered, _kernel, _quantile, _loss

D = timedelta(days=1)
T = datetime(2025, 1, 1, tzinfo=timezone.utc)
CAL, TEST, END = T+30*D, T+42*D, T+54*D
C = Contract('SIM','INDEX','A1',T+90*D,10000,'CE',25)


def fixture():
    xs, ys = [], []
    for i in range(54):
        t = T+i*D+timedelta(hours=10)
        p = 90+i*7%19
        x = Snapshot(C,t,t,p,.2+(i%5)/100,9990+i%21,p+i%6)
        end = t+timedelta(minutes=15)
        xs.append(x)
        ys.append(Label(C,t,end,end,p+(i*3%9)-4))
    return xs, ys


def run(xs, ys):
    return evaluate(xs,ys,calibration=CAL,test=TEST,as_of=END)


def train(xs, ys):
    return fit(xs[:42],ys[:42],calibration=CAL,test=TEST,as_of=TEST)


class Research(unittest.TestCase):
    def setUp(self):
        self.x, self.y = fixture()

    def test_diagnostics(self):
        report = run(self.x,self.y)
        self.assertEqual(report,run(self.x,self.y))
        self.assertEqual(set(report),{'classical','inspired'})
        for r in report.values():
            self.assertEqual(r['counts'],(30,12,12))
            self.assertTrue(0 <= r['raw_coverage'] <= r['coverage'] <= 1)
            self.assertTrue(all(isfinite(r[k]) and r[k]>=0 for k in ('mae','pinball','width')))

    def test_no_leakage(self):
        a = train(self.x,self.y)
        self.y[-1] = replace(self.y[-1],premium=500)
        self.assertEqual(a,train(self.x,self.y))
        self.assertIsNone(fit(self.x,self.y,calibration=CAL,test=TEST,as_of=TEST))
        for i in range(30,42):
            self.x[i] = replace(self.x[i],iv=5,peak=1000)
        b = train(self.x,self.y)
        for k,m in a.items():
            self.assertEqual(replace(m,padding=0),replace(b[k],padding=0))
            self.assertGreater(b[k].padding,800)
            self.assertIsNone(m.predict(self.x[0],as_of=self.x[0].as_of))

    def test_purge_embargo(self):
        self.y[29] = replace(self.y[29],matured=CAL+ D)
        self.y[41] = replace(self.y[41],matured=TEST-timedelta(minutes=30))
        self.assertEqual(run(self.x,self.y)['inspired']['counts'],(29,11,12))

    def test_invalid_and_unavailable(self):
        x = self.x[-1]
        for changes in (dict(iv=None),dict(iv=float('nan')),dict(contract=None),
                        dict(contract=replace(C,instrument='')),dict(available=END),
                        dict(peak=0),dict(as_of=T.replace(tzinfo=None))):
            self.assertIsNone(run(self.x[:-1]+[replace(x,**changes)],self.y))
        y = self.y[-1]
        for changes in (dict(matured=END+D),dict(matured=y.origin),dict(end=END),
                        dict(premium=float('inf')),dict(contract=replace(C,lot=1)),
                        dict(contract=replace(C,strike_ticks=9999)),dict(origin=T)):
            self.assertIsNone(run(self.x,self.y[:-1]+[replace(y,**changes)]))

    def test_bounds(self):
        for x,y in ((self.x*3,self.y*3),(self.x[::-1],self.y[::-1]),(self.x,[])):
            with self.assertRaises(ValueError):
                run(x,y)
        self.assertIsNone(run(self.x[:46],self.y[:46]))
        self.assertIsNone(
                          train(self.x[:18],self.y[:18]))
        self.assertIsNone(train(self.x[:36],self.y[:36]))

    def test_singular(self):
        from ml_premium_exit.models import _ridge
        for mode in (True,False):
            a = _ridge([(0.,)*5]*32,[1.]*32,mode)
            self.assertAlmostEqual(sum(a),32/32.05)
            self.assertAlmostEqual(_kernel((0.,),(1.,),mode),.5 if mode else .36787944117)

    def test_crossing_and_fit(self):
        self.assertEqual(_ordered([9,-2,4]),(0.,4,9))
        for q in (.1,.5,.9):
            y = [.2,.3,.6,.8,.9]
            w, = _quantile([(1.,)]*5,y,q)
            self.assertLess(sum(_loss(v-w,q) for v in y),sum(_loss(v,q) for v in y))
        for m in train(self.x,self.y).values():
            x = self.x[-1]
            p, interval = m.predict(x,as_of=x.as_of)
            self.assertEqual(tuple(sorted(interval)),interval)
            self.assertIsNone(m.predict(x,as_of=END))
            self.assertIsNone(m.predict(replace(x,iv=None),as_of=x.as_of))
