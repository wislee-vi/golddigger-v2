"""Bounded, append-only research records. Use one connection per worker."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
import re
import sqlite3

IST = timezone(timedelta(hours=5, minutes=30))
LIBRARIES = ('success', 'mistake', 'market', 'opportunity', 'strategy')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(t):
    require(isinstance(t, datetime) and t.utcoffset() is not None, 'aware timestamp')
    return t.astimezone(IST).isoformat(timespec='microseconds')


def digest(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'SHA256')
    return value


def token(value):
    require(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}', value), 'identifier')
    return value


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)


def fingerprint(obj):
    return sha256(encode(obj).encode()).hexdigest()


class Store:
    def __init__(self, path=':memory:', limit=10000):
        require(type(limit) is int and 1 <= limit <= 100000, 'capacity')
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            PRAGMA recursive_triggers=ON;
            CREATE TABLE IF NOT EXISTS settings(cap INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS features(key TEXT PRIMARY KEY, body TEXT, checksum TEXT);
            CREATE TABLE IF NOT EXISTS records(
                kind TEXT NOT NULL, id TEXT NOT NULL, at TEXT NOT NULL,
                body TEXT NOT NULL, PRIMARY KEY(kind,id));
            CREATE INDEX IF NOT EXISTS timeline ON records(kind,at);
            CREATE TRIGGER IF NOT EXISTS immutable BEFORE UPDATE ON records
            BEGIN SELECT RAISE(ABORT,'immutable'); END;
            CREATE TRIGGER IF NOT EXISTS permanent BEFORE DELETE ON records
            BEGIN SELECT RAISE(ABORT,'immutable'); END;
            CREATE TRIGGER IF NOT EXISTS unique_record BEFORE INSERT ON records
            WHEN EXISTS(SELECT 1 FROM records WHERE kind=new.kind AND id=new.id)
            BEGIN SELECT RAISE(ABORT,'duplicate'); END;
        """)
        with self.db:
            self.db.execute('INSERT INTO settings SELECT ? WHERE NOT EXISTS(SELECT 1 FROM settings)', (limit,))
            self.limit = self.db.execute('SELECT cap FROM settings').fetchone()[0]
            require(limit == self.limit, 'capacity differs from existing store')

    def _append(self, kind, key, at, payload):
        body = encode(dict(payload, record_version=1))
        require(len(body) <= 4096, 'record size')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            count = self.db.execute('SELECT count(*) FROM records WHERE kind=?', (kind,)).fetchone()[0]
            require(count < self.limit, 'library full')
            if kind == 'proposal':
                last, used = self.db.execute(
                    "SELECT max(at),count(CASE WHEN at>=? THEN 1 END) FROM records WHERE kind='proposal'",
                    (at[:10],)).fetchone()
                require(not last or at >= last, 'backdated')
                require(used < 3 and count < 1024, 'proposal budget')
            self.db.execute('INSERT INTO records VALUES(?,?,?,?)', (kind, key, at, body))
        return key

    def remember(self, library, at, expires, source_hash, feature_version, finding,
                 sessions, status='HYPOTHESIS'):
        require(library in LIBRARIES and stamp(at) < stamp(expires), 'library or expiry')
        require(type(sessions) is int and sessions >= 0, 'session count')
        require(status in ('HYPOTHESIS','SHADOW','REJECTED','VALIDATED','RETIRED'), 'status')
        body = dict(source=digest(source_hash), feature_version=token(feature_version),
                    finding=token(finding), sessions=sessions, status=status, expires=stamp(expires))
        return self._append(library, fingerprint([library, body]), stamp(at), body)

    def label(self, feature_key, end, horizon, available, value, source_hash):
        require(type(horizon) is int and horizon in (5,15,30,60,120), 'horizon')
        maturity = end.astimezone(IST) + timedelta(minutes=horizon)
        require(stamp(end)[:10] == stamp(maturity)[:10] and stamp(maturity)[11:19] <= '15:30:00'
                and stamp(available) >= stamp(maturity), 'immature or cross-session label')
        require(type(value) in (int,float) and math.isfinite(value), 'label')
        row = self.db.execute('SELECT body,checksum FROM features WHERE key=?',(digest(feature_key),)).fetchone()
        require(row and fingerprint([feature_key,row[0]]) == row[1] and
                json.loads(row[0])['end'] == stamp(end), 'unknown feature or end')
        return self._append('label', fingerprint([feature_key,horizon]), stamp(available),
                            dict(feature=feature_key,horizon=horizon,value=value,source=digest(source_hash)))

    def read(self, kind, as_of):
        require(kind in (*LIBRARIES,'audit','proposal','label'), 'kind')
        at = stamp(as_of)
        rows = self.db.execute('SELECT id,at,body FROM records WHERE kind=? AND at<=? ORDER BY at,id',
                               (kind,at))
        for key, when, body in rows:
            data = json.loads(body)
            if 'expires' not in data or data['expires'] > at:
                yield dict(data, id=key, at=when)
