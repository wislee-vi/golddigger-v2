import unittest,copy,json,tempfile,sqlite3
from pathlib import Path
from qne import cycle,validate_view,digest,ProtectedJournal
class T(unittest.TestCase):
 def setUp(self):
  self.q=json.loads(Path('/var/lib/gdv2-test/088-handoff/report.json').read_text())['qne_input'];self.j=ProtectedJournal(':memory:',max_events=24);self.addCleanup(self.j.close)
 def fix(self):self.q['view_sha256']=digest({k:v for k,v in self.q.items() if k!='view_sha256'})
 def run_cycle(self):return cycle(self.j,self.q,self.q['asof'],'fixture')
 def test_interfaces(self):
  a=self.run_cycle();self.assertEqual((a['native_interfaces'],a['native_abstentions'],a['frames']),(12,12,16));self.assertEqual(a['action'],'WAIT');self.assertFalse(a['execution_allowed']);self.assertFalse(self.run_cycle()['committed'])
 def test_tamper(self):self.q['frames']['nifty:1']['feature']['close']=1;self.assertRaises(ValueError,self.run_cycle)
 def test_future(self):self.q['frames']['nifty:1']['feature']['end']=self.q['asof']+60;self.fix();self.assertRaises(ValueError,self.run_cycle)
 def test_authority(self):self.q['execution_authority']=True;self.fix();self.assertRaises(ValueError,self.run_cycle)
 def test_missing_frame(self):del self.q['frames']['nifty:1'];self.fix();self.assertRaises(ValueError,self.run_cycle)
 def test_receipt(self):self.assertRaises(ValueError,cycle,self.j,self.q,self.q['asof']-1,'fixture')
 def test_atomic_capacity(self):
  self.j.max_events=11;self.assertRaises(OverflowError,self.run_cycle);self.assertEqual(self.j.db.execute('select count(*) from events').fetchone()[0],0)
 def test_journal_guard(self):self.run_cycle();self.assertRaises(sqlite3.IntegrityError,self.j.db.execute,'delete from events')
