"""Single-study SQLite write-ahead intent and verified replay log."""
import sqlite3
from pathlib import Path

from core.contracts import canonical, require
from integration.runner import digest


class Journal:
    def __init__(self, path, study, candidate, units):
        require(type(study) is str and study.strip() and str(path) not in ("", ":memory:"),
                "file and study required")
        self.identity = digest(["hardening-v1", study, candidate, units])
        self.db = sqlite3.connect(Path(path).absolute())
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute("CREATE TABLE IF NOT EXISTS head(id TEXT, n INTEGER, tail TEXT)")
                self.db.execute("""CREATE TABLE IF NOT EXISTS log(
                    seq INTEGER PRIMARY KEY, stamp TEXT UNIQUE, request TEXT,
                    entry TEXT, outcome TEXT, checksum TEXT)""")
                if not self.db.execute("SELECT 1 FROM head").fetchone():
                    self.db.execute("INSERT INTO head VALUES (?,0,?)",
                                    (self.identity, self.identity))
                self.history()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.db.close()

    def history(self):
        tail = self.identity
        rows = []
        for n, stamp, request, entry, outcome, checksum in self.db.execute(
                "SELECT * FROM log ORDER BY seq"):
            require(n == len(rows)+1 and outcome is not None, "gap or unfinished intent")
            tail = digest([tail, n, stamp, request, entry, outcome])
            require(checksum == tail, "journal mismatch")
            rows.append((stamp, request, entry, outcome, tail))
        require(self.db.execute("SELECT * FROM head").fetchall() ==
                [(self.identity, len(rows), tail)], "study or history mismatch")
        return rows

    def begin(self, n, previous, stamp, request):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            require(self.db.execute("SELECT * FROM head").fetchall() ==
                    [(self.identity, n-1, previous)], "stale writer")
            self.db.execute("INSERT INTO log(seq,stamp,request) VALUES(?,?,?)",
                            (n, stamp, request))

    def checkpoint(self, n, event):
        with self.db:
            changed = self.db.execute("""UPDATE log SET entry=? WHERE seq=?
                AND entry IS NULL AND outcome IS NULL""", (canonical(event.to_dict()), n))
            require(changed.rowcount == 1, "unexpected entry")

    def finish(self, n, outcome):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            previous, = self.db.execute("SELECT tail FROM head WHERE id=? AND n=?",
                                        (self.identity, n-1)).fetchone()
            stamp, request, entry = self.db.execute(
                "SELECT stamp,request,entry FROM log WHERE seq=? AND outcome IS NULL",
                (n,)).fetchone()
            tail = digest([previous, n, stamp, request, entry, outcome])
            self.db.execute("UPDATE log SET outcome=?,checksum=? WHERE seq=?", (outcome, tail, n))
            self.db.execute("UPDATE head SET n=?,tail=?", (n, tail))
        return tail
