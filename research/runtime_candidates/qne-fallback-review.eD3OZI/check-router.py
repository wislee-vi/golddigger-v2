from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import sqlite3
from router import publish,readback,historical_rows
class RouterTests(TestCase):
 def test_fixture_readback_and_retry(self):
  with TemporaryDirectory() as p:
   p=Path(p);a=publish(p,'fixture',{'synthetic_only':True})
   self.assertEqual(12,a['typed_inputs'])
   self.assertEqual(a,readback(p,'fixture',a['cycle_id']))
   self.assertEqual(a,publish(p,'fixture',{'synthetic_only':True}))
   with sqlite3.connect(p/'fixture.sqlite3') as c:self.assertEqual((12,),c.execute('select count(*) from events').fetchone())
 def test_refuses_forged_authority(self):
  with self.assertRaisesRegex(ValueError,'authority'):historical_rows({'scope':'retrospective_typed_index_only','independent_holdout':False,'production_certified':False,'execution_authority':True})
 def test_refuses_model_inventory_gap(self):
  with self.assertRaisesRegex(ValueError,'inventory'):historical_rows({'scope':'retrospective_typed_index_only','independent_holdout':False,'production_certified':False,'execution_authority':False,'models':{}})
 def test_refuses_mixed_or_incomplete_session_and_leaves_no_events(self):
  with TemporaryDirectory() as p:
   p=Path(p)
   with self.assertRaisesRegex(ValueError,'daily envelope mismatch'):
    publish(p,'index',{'session':'2026-12-16','daily':{'session':'2026-12-15','scope':'retrospective_daily_index_only'},'direction':{'session':'2026-12-16'}})
   self.assertFalse((p/'index.sqlite3').exists())
 def test_readback_rejects_changed_receipt(self):
  with TemporaryDirectory() as p:
   p=Path(p);r=publish(p,'fixture',{'synthetic_only':True});cid=r['cycle_id']
   f=p/(cid+'.json');f.write_text(f.read_text().replace('"research_output"','"forged"',1))
   with self.assertRaisesRegex(ValueError,'differs from journal'):readback(p,'fixture',cid)
if __name__=='__main__':main(verbosity=2)
