import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from operations.workflow import Workflow, DAG, task_id
from operations.releases import Release, Rollback, Review, fingerprint, check_review, validate_rollback


def report(w, now, **updates):
    flags = dict(healthy=True, resources_ok=True, reconciled=True, unresolved=0)
    w.observe(now, **(flags | updates))


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'study'
        self.w = self.open(self.path)

    def open(self, path):
        w = Workflow(path, 'synthetic-v1')
        self.addCleanup(w.close)
        return w

    def complete(self, stage, now=1):
        token = self.w.claim(stage, now)
        self.assertTrue(token)
        self.assertTrue(self.w.finish(stage, token, now, success=True))
        self.assertFalse(self.w.finish(stage, token, now, success=True))
        self.assertIsNone(self.w.claim(stage, now))

    def test_dependencies_and_join(self):
        w = self.w
        self.assertIsNone(w.claim('preflight', 0))
        report(w, 1)
        self.assertIsNone(w.claim('archive', 1))
        for stage in DAG:
            if stage == 'reconciliation':
                self.assertIsNone(w.claim('mining', 1))
            self.complete(stage)
        self.assertEqual(len(set(j['id'] for j in w.status(1)['jobs'].values())), len(DAG))
        self.assertNotEqual(task_id('other', 'archive'), task_id('synthetic-v1', 'archive'))
        with self.assertRaises(ValueError):
            Workflow(self.path, 'other')

    def test_restart_fencing(self):
        report(self.w, 1)
        old = self.w.claim('preflight', 1)
        second = self.open(self.path)
        self.assertIsNone(second.claim('preflight', 2))
        self.w.close()
        self.assertFalse(second.finish('preflight', old, 61, success=True))
        self.assertIsNone(second.claim('preflight', 65))
        new = second.claim('preflight', 66)
        self.assertFalse(second.finish('preflight', old, 67, success=True))
        self.assertTrue(second.finish('preflight', new, 67, success=True))
        self.assertIsNone(self.open(self.path).claim('preflight', 68))
        with self.assertRaises(ValueError):
            second.status(67)

    def test_retry_ceiling(self):
        report(self.w, 0)
        for t in (0, 5, 15):
            token = self.w.claim('preflight', t)
            self.assertTrue(self.w.finish('preflight', token, t, success=False))
            self.assertIsNone(self.w.claim('preflight', t + 1))
        jobs = self.open(self.path).status(50)['jobs']
        self.assertEqual(jobs['preflight']['status'], 'failed')
        self.assertEqual(jobs['risk_review']['status'], 'quarantined')
        self.assertIsNone(self.w.claim('preflight', 51))

    def test_unresolved_and_pressure(self):
        w = self.w
        report(w, 0)
        token = w.claim('preflight', 0)
        for bad in (dict(unresolved=1), dict(healthy=False), dict(resources_ok=False),
                    dict(reconciled=False)):
            report(w, 1, **bad)
            self.assertFalse(w.status(1)['healthy_for_work'])
            self.assertIsNone(w.claim('preflight', 1))
        report(w, 6)
        self.assertFalse(w.finish('preflight', token, 6, success=True))
        self.assertIsNone(w.claim('preflight', 126))
        with self.assertRaises(ValueError):
            report(w, 127, unresolved=False)

    def test_backup_and_resource_limit(self):
        w = self.w
        report(w, 1)
        for stage in ('preflight', 'staging', 'validation', 'archive'):
            self.complete(stage)
        target = self.path.with_suffix('.bak')
        w.backup(target)
        with self.assertRaises(FileExistsError):
            w.backup(target)
        w.claim('features', 2)
        self.assertIsNone(w.claim('reconciliation', 2))
        with self.assertRaises(ValueError):
            w.backup(self.path.with_suffix('.busy'))
        w.close()
        restored = self.open(target)
        self.assertIsNone(restored.claim('features', 3))
        report(restored, 3)
        self.assertIsNone(restored.claim('archive', 3))
        self.assertTrue(restored.claim('features', 3))


class Manifests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2025, 1, 2, tzinfo=timezone.utc)
        base = dict(neighbors=10, radius=1., scale=1., kernel='euclidean')
        challenger = dict(base, neighbors=12)
        self.row = dict(record_version=1, id=fingerprint(challenger), at=self.now.isoformat(),
                        baseline=base, challenger=challenger, factor='neighbors',
                        evidence='e'*64, status='review_pending')
        self.blobs = dict(artifact=b'old', backup=b'checkpoint', reverse_migration=b'reverse')
        rollback = Rollback('0'*64, *(sha256(b).hexdigest() for b in self.blobs.values()))
        self.release = Release('a'*40, 'b'*64, 'c'*64, 'd'*64, 'f'*64,
                               (('python', '3.12.3'),), '1'*64, fingerprint(self.row),
                               'reviewer', rollback)
        self.review = Review(self.release.digest, 'reviewer', self.now, True, True, True, True)

    def test_rollback_drill(self):
        r = self.release
        args = dict(expected_release=r.digest, previous='0'*64, **self.blobs)
        validate_rollback(r, **args)
        for field in self.blobs:
            with self.assertRaises(ValueError):
                validate_rollback(r, **(args | {field: b'changed'}))
        with self.assertRaises(ValueError):
            validate_rollback(replace(r, data='9'*64), **args)
        with self.assertRaises(FrozenInstanceError):
            r.rollback.artifact = 'a'*64
        for change in (dict(dependencies=[('a', '1.0')]), dict(commit='main'),
                       dict(dependencies=(('a', 'latest'),)), dict(artifact=r.rollback.artifact)):
            with self.assertRaises(ValueError):
                replace(r, **change)

    def test_manual_only(self):
        def check(review):
            return check_review(self.row, self.release, review,
                                human_reviewers={'reviewer'}, now=self.now)
        self.assertEqual(check(self.review), 'research_review_checked')
        for field in ('manual_approval', 'independent_pass', 'risk_pass', 'concerns_answered'):
            with self.assertRaises(ValueError):
                check(replace(self.review, **{field: 1}))
        for change in (dict(reviewer='opus'), dict(at=self.now + timedelta(seconds=1)),
                       dict(release='3'*64)):
            with self.assertRaises(ValueError):
                check(replace(self.review, **change))
        self.row['evidence'] = '9'*64
        with self.assertRaises(ValueError):
            check(self.review)

    def test_pending_version_and_factor(self):
        for change in (dict(status='approved'), dict(record_version=True), dict(factor='scale')):
            row = self.row | change
            release = replace(self.release, proposal=fingerprint(row))
            with self.assertRaises(ValueError):
                check_review(row, release, replace(self.review, release=release.digest),
                             human_reviewers={'reviewer'}, now=self.now)
