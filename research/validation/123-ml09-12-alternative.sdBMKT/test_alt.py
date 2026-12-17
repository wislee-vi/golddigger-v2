import unittest,json
from datetime import datetime,timedelta
from unittest.mock import patch
from alternatives import duration,calculate,report
T=1770000000
def row(t,i=20,ok=True):
 j=i+15
 return (f'{t}:{i}:15:'+'a'*64,t,15,i,j,t+(i+1)*60+5,23000.,.01,json.dumps({'up':.7,'range':.2,'down':.1}),
  t+(j+1)*60+5 if ok else None,'up' if ok else None,1 if ok else None)
class Tests(unittest.TestCase):
 def test_zero_release_from_descriptive_records(self):
  t=datetime(2026,12,11,10); r=duration([(t,t+timedelta(minutes=20),'X',()),(t,t+timedelta(minutes=30),'X',())],{},{t.date()},4,'fixture')
  self.assertEqual((r['supported_duration_range_episodes'],r['distinct_utc_entry_days_with_bounded_duration'],r['eligible_training_rows']),(2,1,0))
 def test_duplicate(self):
  with self.assertRaisesRegex(ValueError,'duplicate'):calculate([row(T),row(T)],[row(T)])
 def test_one_per_session_not_selected_by_maturity(self):
  rows=[row(T,ok=False),row(T,i=22),row(T+86400)]
  r=calculate(rows,rows);self.assertEqual((r['clock_keys_joined'],r['both_outcomes_matured'],r['selected_one_per_session'],r['behaviour_rows_after_dedup']),(3,2,2,1))
 def test_late_issue_and_early_outcome(self):
  a=list(row(T));a[5]=T+(a[4]+1)*60
  with self.assertRaisesRegex(ValueError,'availability'):calculate([tuple(a)],[])
  a=list(row(T));a[9]-=1
  with self.assertRaisesRegex(ValueError,'outcome'):calculate([tuple(a)],[])
 def test_different_issue_clock_is_quarantined(self):
  a=list(row(T));a[5]+=1
  r=calculate([tuple(a),row(T,22)],[row(T),row(T,22)])
  self.assertEqual((r['quarantined_issue_clock_mismatch'],r['exact_issue_matches'],r['behaviour_rows_after_dedup']),(1,1,1))
 def test_probability_mismatch(self):
  a=list(row(T));a[8]=json.dumps({'up':.6,'range':.2,'down':.2})
  with self.assertRaisesRegex(ValueError,'conflicts'):calculate([tuple(a)],[row(T)])
 def test_label_mismatch(self):
  a=list(row(T));a[10]='down';a[11]=0
  with self.assertRaisesRegex(ValueError,'outcome conflicts'):calculate([tuple(a)],[row(T)])
 def test_fail_closed(self):
  with patch('alternatives.check_arch',side_effect=ValueError),patch('alternatives.check_conf',side_effect=ValueError):r=report()
  self.assertTrue(all(x['abstained'] and not x['eligible_training_rows'] and not x['execution_authority'] for x in r['models'].values()))
