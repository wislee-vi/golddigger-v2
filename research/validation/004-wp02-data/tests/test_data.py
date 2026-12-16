"""Synthetic fixtures only. No exchange observations or real calendar assertions."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from core.contracts import Instrument, canonical
from data import ingest, quote_at

DAY = "2026-11-02"
FIRST = DAY + "T09:16:00+05:30"
LAST = DAY + "T09:17:00+05:30"
EARLY = DAY + "T03:00:00Z"
OPTION = dict(expiry="2026-12-29", strike=25000, side="CE", lot_size=65)
ID = Instrument.from_dict(OPTION).instrument_id


class SyntheticData(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "archive.db"
        meta = dict(session_date=DAY, kind="synthetic", exchange="NSE")
        self.calendar = dict(meta, available_at=EARLY, opens="09:15", closes="09:17")
        self.master = dict(meta, available_at=EARLY, monthly=[OPTION], indices=["NIFTY"])
        self.rows = [
            dict(instrument_id=name, instrument=option, observed_at=t, published_at=t, ingested_at=t,
                 available_at=t, open=100, low=99, high=103, close=101)
            for t in (FIRST, LAST) for name, option in ((ID, OPTION), ("NIFTY", None))]
        self.source = dict(meta, source_id="synthetic-test", rows=self.rows)

    def inputs(self):
        return {k: json.dumps(getattr(self, k)).encode() for k in ("calendar", "master", "source")}

    def load(self, raw=None, expected=None, cutoff=LAST):
        raw = raw or self.inputs()
        hashes = {k: sha256(v).hexdigest() for k, v in raw.items()}
        return ingest(self.db, DAY, "synthetic", raw, expected or hashes, cutoff)

    def read(self, decision=FIRST, name=ID):
        return quote_at(self.db, DAY, "synthetic", name, FIRST, decision)

    def reject(self, reason, **kwargs):
        report = self.load(**kwargs)
        self.assertIn(reason, report["errors"])
        self.assertEqual(report["status"], "quarantine")
        return report

    def test_availability(self):
        self.rows[0]["available_at"] = LAST
        self.reject("future", cutoff=FIRST)
        self.assertEqual(self.load()["status"], "canonical")
        self.assertIsNone(self.read())
        self.assertEqual(self.read(LAST)["close"], 101)
        self.assertIsNone(self.read(EARLY))
        self.assertIsNone(self.read(name="ATM"))
        self.assertIsNone(quote_at(self.db, DAY, "observed", ID, FIRST, LAST))

    def test_timestamp(self):
        for stamp in (FIRST[:-6], FIRST.replace("T", " "), FIRST+"Z", "bad",
                      FIRST[:-6]+"-00:00", FIRST.replace("11-02", "02-30")):
            with self.subTest(stamp=stamp):
                self.rows[0]["observed_at"] = stamp
                self.reject("timestamp")

    def test_calendar(self):
        self.rows[0]["observed_at"] = DAY+"T03:46:00Z"
        self.assertEqual(self.load()["status"], "canonical")
        for stamp in (EARLY, FIRST.replace("16:00", "16:01"), FIRST.replace("02T", "03T")):
            self.rows[0]["observed_at"] = stamp
            self.reject("session")
        self.calendar["opens"] = None
        self.reject("calendar")

    def test_vintages(self):
        self.rows[0]["revised_at"] = LAST
        self.reject("chronology")
        self.rows[0]["available_at"] = LAST
        self.master["available_at"] = LAST
        self.reject("master")

    def test_identity(self):
        for change in (dict(expiry="2026-12-22"), dict(lot_size=64), dict(side="PE"),
                       dict(strike=25100), dict(lot_size=True), dict(expiry=None)):
            self.rows[0]["instrument"] = dict(OPTION, **change)
            self.reject("contract")
        self.rows[0].update(instrument=OPTION, instrument_id="MONTH2")
        self.reject("contract")
        self.master["monthly"] = []
        self.reject("contract")

    def test_gap(self):
        self.rows.pop(0)
        report = self.reject("missing_quote")
        self.assertEqual(report["gaps"], [[ID, FIRST]])
        self.assertIsNone(self.read())
        self.rows.clear()
        self.assertEqual(len(self.reject("missing_quote")["gaps"]), 4)

    def test_duplicates(self):
        self.rows.append(dict(self.rows[0]))
        self.reject("duplicate")
        self.rows[-1]["close"] = 102
        self.reject("conflict")

    def test_measurements(self):
        for changes in (dict(close=None), dict(high=98), dict(volume=-1), dict(oi=True),
                        dict(iv=float("inf")), dict(bid=105, ask=104), dict(low=0)):
            self.rows[0].update(changes)
            self.reject("measurement")
            for key in changes:
                self.rows[0].pop(key)
            self.rows[0].update(close=101, high=103, low=99)

    def test_provenance(self):
        raw = self.inputs()
        pairs = sorted([k, sha256(v).hexdigest()] for k, v in raw.items())
        for key in raw:
            self.reject("checksum", raw=dict(raw, **{key: raw[key]+b" "}), expected=dict(pairs))
        report = self.load()
        self.assertEqual(report["source_hash"], sha256(canonical(pairs).encode()).hexdigest())
        self.assertEqual(self.read()["source_hash"], report["source_hash"])
        self.assertIn("bid", self.read()["missing_mask"])
        self.source["kind"] = "observed"
        self.reject("source")

    def test_restart_and_revision(self):
        first = self.load()
        self.assertEqual(first, self.load())
        self.rows[0]["close"] = 102
        self.reject("revision")
        self.assertEqual(self.read()["close"], 101)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM staging").fetchone()[0], 2)

    def test_rollback(self):
        self.reject("future", cutoff=FIRST)
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TRIGGER fail BEFORE INSERT ON canonical BEGIN SELECT RAISE(ABORT,'fault'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.load()
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM bars").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM staging").fetchone()[0], 2)
            db.execute("DROP TRIGGER fail")
        self.assertEqual(self.load()["status"], "canonical")

    def test_lock(self):
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: self.load(), range(8)))
        self.assertEqual(results, [results[0]]*8)
        self.assertEqual(self.read()["close"], 101)

    def test_corrupt_restart(self):
        self.load()
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE bars SET payload='{}'")
        with self.assertRaises(ValueError):
            self.read()
        with self.assertRaises(ValueError):
            self.load()

    def test_schema_and_ingestion(self):
        self.rows[0]["ingested_at"] = LAST
        self.reject("chronology")
        self.rows[0]["ingested_at"] = FIRST
        self.rows[0]["future_label"] = 42
        self.reject("schema")
        raw = self.inputs()
        raw["source"] = b'{"rows":[],' + raw["source"][1:]
        self.reject("source", raw=raw)

    def test_expired_and_ambiguous_master(self):
        self.master["monthly"].append(dict(OPTION, lot_size=42))
        self.reject("master")
        self.master["monthly"] = [dict(OPTION, expiry="2026-10-31")]
        self.reject("master")

    def test_no_month_code_fallback(self):
        self.rows[0]["instrument"] = {"expiryCode": 2, "strike": 25000}
        self.reject("contract")
        self.assertIsNone(self.read())
