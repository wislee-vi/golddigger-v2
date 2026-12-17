import unittest,tempfile,sqlite3,json
from datetime import datetime,timedelta
from pathlib import Path
from paper_gate import IST,process,write_audit,daily_totals,AUTHORITY

class DailyTotals(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.p=Path(self.temp.name); self.db=self.p/'audit.sqlite3'; self.src=self.p/'source.json'
        self.t=datetime(2026,12,16,13,0,tzinfo=IST)
        write_audit(self.db,self.t,'a'*64,[])
        write_audit(self.db,self.t+timedelta(minutes=1),'b'*64,[{'fixture':True}])
    def snapshot(self,at):
        self.src.write_text(json.dumps(dict(mode='SHADOW_READ_ONLY',at=at.isoformat(),market_open=True,entry_window=True,decisions=[])))
    def check(self,when,count=2,blocked=1):
        r=process(self.src,self.db,when)
        self.assertEqual(r['audited_cycles_today'],count); self.assertEqual(r['blocked_candidate_observations_today'],blocked)
        self.assertTrue(r['audit_totals_available'])
        for k,v in AUTHORITY.items():self.assertIs(r[k],v)
        self.assertEqual(r['scored_fills'],0); self.assertIsNone(r['pnl'])
        return r
    def test_stale_close(self):
        self.snapshot(self.t); self.assertEqual(self.check(self.t.replace(hour=16))['state'],'waiting_for_fresh_source')
    def test_missing(self):self.assertEqual(self.check(self.t)['state'],'waiting_for_source')
    def test_corrupt_snapshot(self):
        self.src.write_text('{'); self.assertEqual(self.check(self.t)['state'],'invalid_shadow_source')
    def test_outside_session(self):
        end=self.t.replace(hour=15,minute=26);self.snapshot(end);self.assertEqual(self.check(end)['state'],'outside_paper_session')
    def test_rollover(self):self.check(self.t+timedelta(days=1),0,0)
    def test_missing_db_distinct_from_zero(self):
        missing=self.p/'missing.sqlite3'; r=process(self.src,missing,self.t)
        self.assertFalse(missing.exists());self.assertIsNone(r['audited_cycles_today']);self.assertFalse(r['audit_totals_available'])
    def test_corrupt_db(self):
        bad=self.p/'bad.sqlite3';bad.write_bytes(b'not sqlite');self.assertEqual(daily_totals(bad,self.t),(None,None))
    def test_duplicate(self):
        self.snapshot(self.t); self.check(self.t); self.check(self.t)
    def test_entry_cutoff(self):
        at=self.t.replace(hour=14,minute=46);self.snapshot(at);self.assertEqual(self.check(at,3,1)['state'],'entry_cutoff')
