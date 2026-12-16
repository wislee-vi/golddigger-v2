"""One sanitized WP02 wire partition, read without staging or publication."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from core.contracts import parse, require
from data.contract_map import contract_map
from data.validate import instant, partition, session, validate

FILES = ("calendar", "master", "source")


@dataclass(frozen=True)
class Archive:
    audit: dict
    minutes: tuple
    listings: dict
    bars: dict

    def closed(self, name: str, end: datetime):
        """Exact on-time close only. No later revisions or backfilling."""
        row = self.bars.get((name, end))
        if row and instant(row["available_at"]) <= end:
            return row


def read(root, key):
    path = root / (key + ".json")
    require(not path.is_symlink() and path.is_file(), "regular JSON file required")
    return path.read_bytes()


def load(directory):
    root = Path(directory)
    proof = read(root, "attestation")
    att = parse(proof.decode())
    require(type(att) is dict and set(att) == {
        "session_date", "kind", "sha256", "vintage_at", "vintage_verified",
        "identity_verified", "closed_minutes_verified", "sanitized", "one_minute"
    }, "attestation schema")
    day, kind = att["session_date"], att["kind"]
    partition(day, kind)
    for flag in ("vintage_verified", "identity_verified", "closed_minutes_verified",
                 "sanitized", "one_minute"):
        require(att[flag] is True, flag)
    vintage = instant(att["vintage_at"])
    raw = {key: read(root, key) for key in FILES}
    hashes = {k: sha256(v).hexdigest() for k, v in raw.items()}
    require(att["sha256"] == hashes, "archive pin mismatch")
    rows, errors, gaps = validate(raw, day, kind, vintage)
    require(not set(errors) - {"missing_quote"}, "invalid WP02 input " + str(errors))
    _, times = session(raw["calendar"], day, kind)
    require(vintage >= max(times), "incomplete session vintage")
    listings = contract_map(parse(raw["master"].decode()), day)
    if kind == "observed":
        require(day != "2026-12-15", "staged session excluded")
    bars = {(r["instrument_id"], instant(r["observed_at"])): r for r in rows}
    late = [[name, t.isoformat()] for (name, t), r in bars.items()
            if instant(r["available_at"]) > t]
    audit = dict(att, attestation_sha256=sha256(proof).hexdigest(),
                 source_id=parse(raw["source"].decode())["source_id"],
                 expected=len(times)*len(listings), supplied=len(rows),
                 missing=gaps, late=late, complete=not gaps and not late)
    return Archive(audit, tuple(sorted(times)), listings, bars)
