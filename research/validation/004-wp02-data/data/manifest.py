"""Local SQLite archive. Each partition has at most one immutable canonical version."""
from contextlib import closing
from hashlib import sha256
import sqlite3

from core.contracts import canonical, parse, require
from .validate import instant, partition, validate

FILES = ("calendar", "master", "source")
DDL = """
CREATE TABLE IF NOT EXISTS staging(
    id TEXT PRIMARY KEY, manifest TEXT, calendar BLOB, master BLOB, source BLOB);
CREATE TABLE IF NOT EXISTS quarantine(id TEXT PRIMARY KEY, report TEXT);
CREATE TABLE IF NOT EXISTS bars(
    id TEXT, name TEXT, observed TEXT, payload TEXT, digest TEXT,
    PRIMARY KEY(id,name,observed));
CREATE TABLE IF NOT EXISTS canonical(
    day TEXT, kind TEXT, id TEXT UNIQUE, report TEXT, PRIMARY KEY(day,kind));
"""


def digest(raw):
    return sha256(raw).hexdigest()


def fingerprint(obj):
    return digest(canonical(obj).encode())


def ingest(path, day, kind, raw, expected, as_of):
    """Stage three byte snapshots and compare against independently supplied SHA-256 pins."""
    partition(day, kind)
    cutoff = instant(as_of)
    raw, expected = dict(raw), dict(expected)
    require(set(raw) == set(FILES) and all(type(v) is bytes for v in raw.values()), "inputs")
    actual = {key: digest(raw[key]) for key in FILES}
    source_hash = fingerprint(sorted(actual.items()))
    manifest = dict(schema_version=1, session_date=day, kind=kind, as_of=cutoff.isoformat(),
                    source_hash=source_hash, hashes=actual, expected_hash=fingerprint(expected))
    job = fingerprint(manifest)
    staged = (canonical(manifest), *(raw[k] for k in FILES))
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.executescript(DDL)
        with db:
            db.execute("INSERT OR IGNORE INTO staging VALUES(?,?,?,?,?)", (job, *staged))
            stored = db.execute("SELECT manifest,calendar,master,source FROM staging WHERE id=?",
                                (job,)).fetchone()
            require(stored == staged, "staging corruption")

        if actual != expected:
            rows, errors, gaps = [], ["checksum"], []
        else:
            rows, errors, gaps = validate(raw, day, kind, cutoff)

        with db:
            # Serialize the partition check and publication across processes.
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT report FROM canonical WHERE day=? AND kind=?",
                               (day, kind)).fetchone()
            if prior and not errors:
                previous = parse(prior[0])
                if previous["source_hash"] == source_hash:
                    check = db.execute(
                        "SELECT payload,digest FROM bars WHERE id=? ORDER BY name,observed",
                        (previous["id"],))
                    for bar, stored_bar in zip(rows, check, strict=True):
                        require(stored_bar == (canonical(bar), fingerprint(bar)), "corrupt restart")
                    return previous
                errors.append("revision")
            report = dict(manifest, id=job, errors=errors, gaps=gaps, valid_keys=len(rows),
                          status="quarantine" if errors else "canonical")
            if errors:
                db.execute("INSERT OR IGNORE INTO quarantine VALUES(?,?)", (job, canonical(report)))
            else:
                db.executemany("INSERT INTO bars VALUES(?,?,?,?,?)", (
                    (job, bar["instrument_id"], bar["observed_at"], canonical(bar), fingerprint(bar))
                    for bar in rows))
                db.execute("INSERT INTO canonical VALUES(?,?,?,?)", (day, kind, job, canonical(report)))
            return report


def quote_at(path, day, kind, instrument_id, observed_at, as_of):
    """Return only the requested closed bar known by as_of. Never search adjacent keys."""
    partition(day, kind)
    observed, cutoff = instant(observed_at), instant(as_of)
    if observed > cutoff or observed.date().isoformat() != day:
        return None
    with closing(sqlite3.connect(path)) as db:
        result = db.execute("""
            SELECT b.payload,b.digest,c.id,s.manifest FROM canonical c
            JOIN bars b ON b.id=c.id JOIN staging s ON s.id=c.id
            WHERE c.day=? AND c.kind=? AND b.name=? AND b.observed=?
        """, (day, kind, instrument_id, observed.isoformat())).fetchone()
    if result is None:
        return None
    payload, checksum, job, manifest = result
    require(digest(payload.encode()) == checksum and digest(manifest.encode()) == job,
            "archive corruption")
    bar = parse(payload)
    require(bar["instrument_id"] == instrument_id and bar["observed_at"] == observed.isoformat()
            and bar["kind"] == kind and bar["session_date"] == day, "archive identity")
    if instant(bar["available_at"]) > cutoff:
        return None
    return dict(bar, source_hash=parse(manifest)["source_hash"])
