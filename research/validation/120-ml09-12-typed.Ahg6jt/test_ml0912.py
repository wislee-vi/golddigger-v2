import unittest,sqlite3
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from datetime import datetime
import ml0912 as a

C={'session':'2026-12-16','asof':int(datetime.fromisoformat('2026-12-16T14:04:20+05:30').timestamp()),'view_sha256':'c'*64}
class Tests(unittest.TestCase):
 def test_native_fixture_outputs(self):
  r=a.fixture_report()
  self.assertEqual(tuple(r),a.MODELS)
  self.assertTrue(all(not s['abstained'] and not s['execution_authority'] and len(s['fit_sha256'])==64 for s in r.values()))
  self.assertEqual(r['ML10']['challenger'][1],'risk')
  self.assertAlmostEqual(sum(r['ML11']['challenger']),1)
  self.assertEqual(r['ML12']['challenger']['status'],'manual_review_required')
  curve=r['ML09']['challenger']
  self.assertTrue(all(0<=b[1]<=x[1]<=1 and x[0]<b[0] for x,b in zip(curve,curve[1:])))
 def test_deterministic(self):
  self.assertEqual(a.pack(a.fixture_report()),a.pack(a.fixture_report()))
 def test_future_availability_and_before_boundary(self):
  d,q=a.fixture_inputs()
  for k in a.MODELS:
   x=q[k]
   with self.subTest(k=k):
    self.assertEqual(a.fixture_report(dict(q,**{k:replace(x,available=x.as_of+1)}),d)[k]['reason'],'invalid_timestamp')
    old=d[k].cutoff-1
    self.assertEqual(a.fixture_report(dict(q,**{k:replace(x,available=old,as_of=old)}),d)[k]['reason'],'before_cutoff')
 def test_actual_always_excludes_fixture(self):
  with patch('ml0912.freeze',side_effect=AssertionError('not actual')):
   r=a.evaluate_actual(C,check_stores=False)
  self.assertEqual(set(r['models']),set(a.MODELS))
  self.assertTrue(all(s['abstained'] and not s['eligible'] and not s['typed_model_input_consumed'] and s['challenger'] is None for s in r['models'].values()))
  self.assertNotIn('synthetic',a.pack(r))
  self.assertEqual(r['models']['ML09']['native_as_of'],C['asof']//60)
  self.assertEqual(r['models']['ML12']['native_as_of'],C['asof'])
 def test_timestamp_mismatch(self):
  for c in (dict(C,session='2026-12-15'),dict(C,asof=True),dict(C,view_sha256='x'*64)):
   with self.assertRaises(ValueError):a.evaluate_actual(c,check_stores=False)
 def test_wrong_label_partition(self):
  d,q=a.fixture_inputs()
  for k in a.MODELS:
   self.assertEqual(a.fixture_report(q,dict(d,**{k:replace(d[k],partition='unseen_holdout')}))[k]['reason'],'unsupported_development')
 def test_no_evidence_source_fallback(self):
  with patch('ml0912.ROOT',Path('/path/that/does/not/exist')):
   r=a.evaluate_actual(C)
  self.assertTrue(all(s['status']=='unavailable_or_unverified' for s in r['source_audit'].values()))
  self.assertTrue(all(s['abstained'] for s in r['models'].values()))
 def test_mixed_epoch_and_bar_offset(self):
  with sqlite3.connect(':memory:') as c:
   c.execute('create table predictions(id text,day integer,issued integer,target integer)')
   c.execute('create table outcomes(id text,scored integer)')
   c.executemany('insert into predictions values(?,?,?,?)',[('a',100000,100800,20),('b',100000,101261,20)])
   c.executemany('insert into outcomes values(?,?)',[('a',101269),('b',101262)])
   r=a.observed_forecast(c)
   self.assertEqual((r['early_outcomes'],r['late_issues']),(1,1))
 def test_mutation_not_available(self):
  self.assertNotIn('approval',a.fixture_report()['ML12']['challenger'])
  self.assertFalse(a.evaluate_actual(C,check_stores=False)['production_certified'])
