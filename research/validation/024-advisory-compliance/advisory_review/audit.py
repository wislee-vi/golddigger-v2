"""Local, serialized append and verified playback."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
VERSION = "local-review/1"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


class Audit:
    def __init__(self, path):
        self.path = Path(path).absolute()

    @staticmethod
    def _read(db):
        previous = "0" * 64
        events = []
        for seq, body, checksum in db.execute("SELECT seq,body,checksum FROM events ORDER BY seq"):
            if seq != len(events) + 1 or digest([previous, seq, body]) != checksum:
                raise ValueError("audit integrity")
            event = json.loads(body)
            if event["schema_version"] != VERSION or event["seq"] != seq:
                raise ValueError("audit version")
            events.append(event)
            previous = checksum
        return events, previous

    def replay(self):
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            return self._read(db)[0]

    def _append(self, build):
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS events "
                       "(seq INTEGER PRIMARY KEY, body TEXT NOT NULL, checksum TEXT NOT NULL)")
            for operation in ("UPDATE", "DELETE"):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS prevent_{operation}
                    BEFORE {operation} ON events BEGIN SELECT RAISE(ABORT,'append only'); END""")
            history, previous = self._read(db)
            now = datetime.now(IST)
            seq = len(history) + 1
            event = dict(build(history, now), seq=seq, schema_version=VERSION,
                         ts_ist=now.isoformat(), review_only=True,
                         execution_allowed=False, auto_promote=False)
            body = json.dumps(event, sort_keys=True, allow_nan=False)
            db.execute("INSERT INTO events VALUES (?,?,?)",
                       (seq, body, digest([previous, seq, body])))
            return event

    def outstanding(self):
        """Unanswered checks by submission, including superseded reviews."""
        history = self.replay()
        answered = {(e["parent"], e["target"]) for e in history if e["status"] == "response"}
        return [(e["seq"], e["record"]["candidate_id"], name)
                for e in history for name in e.get("pending", [])
                if (e["seq"], name) not in answered]
