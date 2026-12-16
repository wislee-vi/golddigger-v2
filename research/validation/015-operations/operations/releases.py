"""Pure research metadata checks. No registry changes or activation."""
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
import re

from .workflow import require


def fingerprint(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return sha256(raw.encode()).hexdigest()


def hashes(*values):
    require(all(type(v) is str and re.fullmatch('[0-9a-f]{64}', v) for v in values),
            'expected SHA-256')


def identity(value):
    require(type(value) is str and re.fullmatch('[A-Za-z0-9_.-]{1,64}', value), 'identifier')


@dataclass(frozen=True)
class Rollback:
    previous: str
    artifact: str
    backup: str
    reverse_migration: str

    def __post_init__(self):
        hashes(self.previous, self.artifact, self.backup, self.reverse_migration)


@dataclass(frozen=True)
class Release:
    commit: str
    config: str
    data: str
    model: str
    artifact: str
    dependencies: tuple
    tests: str
    proposal: str
    approver: str
    rollback: Rollback

    def __post_init__(self):
        require(type(self.commit) is str and re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', self.commit),
                'commit')
        hashes(self.config, self.data, self.model, self.artifact, self.tests, self.proposal)
        identity(self.approver)
        require(type(self.rollback) is Rollback and self.rollback.artifact != self.artifact,
                'rollback must restore a different artifact')
        pins = self.dependencies
        require(type(pins) is tuple and 0 < len(pins) <= 256, 'dependencies')
        seen = set()
        for pin in pins:
            require(type(pin) is tuple and len(pin) == 2, 'pin')
            name, version = pin
            identity(name)
            key = re.sub('[-_.]+', '-', name.lower())
            require(key not in seen and type(version) is str
                    and re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}', version), 'exact unique version')
            seen.add(key)
        require(tuple(sorted(pins)) == pins, 'sort dependencies')

    @property
    def digest(self):
        return fingerprint(asdict(self))


def validate_rollback(release, *, expected_release, previous, artifact, backup, reverse_migration):
    """Compare against independently retained manifest and actual local fixture bytes."""
    hashes(expected_release, previous)
    require(type(release) is Release and release.digest == expected_release
            and previous != expected_release, 'release mismatch')
    blobs = (artifact, backup, reverse_migration)
    require(all(type(b) is bytes and b for b in blobs), 'missing recovery bytes')
    require(release.rollback == Rollback(previous, *(sha256(b).hexdigest() for b in blobs)),
            'recovery mismatch')


@dataclass(frozen=True)
class Review:
    release: str
    reviewer: str
    at: datetime
    independent_pass: bool
    risk_pass: bool
    concerns_answered: bool
    manual_approval: bool


def check_review(row, release, review, *, human_reviewers, now):
    """Validate a staged 012 proposal snapshot without writing a decision to it."""
    require(type(release) is Release and type(review) is Review, 'review records')
    require(type(row) is dict and set(row) == {
        'record_version', 'id', 'at', 'baseline', 'challenger', 'factor', 'evidence', 'status'
    } and type(row['record_version']) is int and row['record_version'] == 1
        and row['status'] == 'review_pending', 'pending proposal')
    hashes(row['id'], row['evidence'], review.release)
    for config in (row['baseline'], row['challenger']):
        require(type(config) is dict and set(config) == {'neighbors','radius','scale','kernel'}
                and type(config['neighbors']) is int and 10 <= config['neighbors'] <= 128
                and config['kernel'] in ('euclidean', 'fidelity')
                and all(type(config[k]) in (int, float) and 0 < config[k] <= 10
                        for k in ('radius', 'scale')), 'model bounds')
    changes = [k for k in row['baseline'] if row['baseline'][k] != row['challenger'][k]]
    require(changes == [row['factor']] and fingerprint(row['challenger']) == row['id']
            and fingerprint(row) == release.proposal and review.release == release.digest,
            'proposal or candidate mismatch')
    require(type(row['at']) is str, 'proposal time')
    proposed = datetime.fromisoformat(row['at'])
    require(all(type(t) is datetime and t.utcoffset() is not None for t in (proposed, review.at, now))
            and proposed <= review.at <= now, 'review time')
    require(type(human_reviewers) in (set, frozenset) and review.reviewer == release.approver
            and review.reviewer in human_reviewers and review.reviewer.lower() not in
            ('opus', 'system', 'auto', 'bot'), 'human reviewer')
    require(all(v is True for v in (review.independent_pass, review.risk_pass,
                                     review.concerns_answered, review.manual_approval)), 'review blocked')
    return 'research_review_checked'
