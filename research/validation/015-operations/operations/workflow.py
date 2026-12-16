"""One private SQLite checkpoint per synthetic study. No task executor."""
from contextlib import contextmanager
from hashlib import sha256
import json
import secrets
import sqlite3
from types import MappingProxyType

DAG = MappingProxyType({
    'preflight': (),
    'staging': ('preflight',),
    'validation': ('staging',),
    'archive': ('validation',),
    'features': ('archive',),
    'reconciliation': ('archive',),
    'mining': ('features', 'reconciliation'),
    'challenger': ('mining',),
    'evaluation': ('challenger',),
    'independent_review': ('evaluation',),
    'risk_review': ('independent_review',),
})
TIMEOUT = 60
ATTEMPTS = 3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def task_id(study, stage):
    require(type(study) is str and 1 <= len(study) <= 128 and stage in DAG, 'identity')
    return sha256(json.dumps(['wp10-v1', study, stage]).encode()).hexdigest()


def ready(state, now):
    return (state['health'] == [True, True, True, 0]
            and now - state['observed'] < 120)


class Workflow:
    def __init__(self, path, study):
        jobs = {name: dict(id=task_id(study, name), attempts=0, status='pending',
                           after=0, token=None, until=0) for name in DAG}
        initial = dict(jobs=jobs, clock=0, health=None, observed=0, log=[])
        self.db = sqlite3.connect(path, timeout=1)
        try:
            self.db.execute('CREATE TABLE IF NOT EXISTS checkpoint (k INTEGER PRIMARY KEY, body TEXT)')
            with self.db:
                self.db.execute('INSERT OR IGNORE INTO checkpoint VALUES(1,?)',
                                (json.dumps(initial),))
                saved = self._read()['jobs']
                require({k: v['id'] for k, v in saved.items()} ==
                        {k: v['id'] for k, v in jobs.items()}, 'wrong study')
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    def _read(self):
        return json.loads(self.db.execute('SELECT body FROM checkpoint WHERE k=1').fetchone()[0])

    @contextmanager
    def _transaction(self, now):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            state = self._read()
            require(type(now) is int and state['clock'] <= now <= 10**12, 'clock')
            state['clock'] = now
            for name, job in state['jobs'].items():
                if job['token'] and now >= job['until']:
                    self._fail(state, name, 'expired')
            yield state
            self.db.execute('UPDATE checkpoint SET body=? WHERE k=1', (json.dumps(state),))

    @staticmethod
    def _log(state, name, event):
        state['log'].append([state['clock'], name, event])
        state['log'] = state['log'][-256:]

    def _fail(self, state, name, reason):
        job = state['jobs'][name]
        job.update(token=None, status='failed' if job['attempts'] >= ATTEMPTS else 'retry',
                   after=state['clock'] + 5 * 2**(job['attempts'] - 1))
        self._log(state, name, reason)

    def observe(self, now, *, healthy, resources_ok, reconciled, unresolved):
        flags = [healthy, resources_ok, reconciled]
        require(all(type(x) is bool for x in flags) and type(unresolved) is int
                and 0 <= unresolved <= 10**9, 'health report')
        with self._transaction(now) as state:
            state.update(health=flags + [unresolved], observed=now)
            self._log(state, 'health', state['health'])
            if not ready(state, now):
                for name, job in state['jobs'].items():
                    if job['token']:
                        self._fail(state, name, 'interrupted')

    def claim(self, name, now):
        """Return a single bearer lease, or None if ineligible."""
        require(name in DAG, 'stage')
        with self._transaction(now) as state:
            jobs = state['jobs']
            job = jobs[name]
            if (not ready(state, now) or any(j['token'] for j in jobs.values())
                    or job['status'] not in ('pending', 'retry') or now < job['after']
                    or any(jobs[d]['status'] != 'done' for d in DAG[name])):
                return None
            token = secrets.token_hex(24)
            job.update(status='leased', attempts=job['attempts'] + 1, token=token,
                       until=min(now + TIMEOUT, state['observed'] + 120))
            self._log(state, name, 'leased')
            return token

    def finish(self, name, token, now, *, success):
        require(name in DAG and type(success) is bool and type(token) is str, 'completion')
        with self._transaction(now) as state:
            job = state['jobs'][name]
            if token != job['token'] or not ready(state, now):
                return False
            if success:
                job.update(status='done', token=None)
                self._log(state, name, 'done')
            else:
                self._fail(state, name, 'error')
            return True

    def status(self, now):
        with self._transaction(now) as state:
            snapshot = json.loads(json.dumps(state))
            snapshot['healthy_for_work'] = ready(state, now)
            snapshot['report'] = (dict(zip(('healthy', 'resources_ok', 'reconciled', 'unresolved'),
                                           state['health'])) if state['health'] else None)
            jobs = snapshot['jobs']
            for name, deps in DAG.items():
                jobs[name].pop('token')
                if any(jobs[d]['status'] in ('failed', 'quarantined') for d in deps):
                    jobs[name]['status'] = 'quarantined'
            return snapshot

    def backup(self, path):
        """Exclusive local snapshot. Restore only offline after fencing old writers."""
        copy = sqlite3.connect(':memory:')
        try:
            self.db.backup(copy)
            state = json.loads(copy.execute('SELECT body FROM checkpoint WHERE k=1').fetchone()[0])
            require(not any(j['token'] for j in state['jobs'].values()), 'busy checkpoint')
            state['health'] = None
            with copy:
                copy.execute('UPDATE checkpoint SET body=? WHERE k=1', (json.dumps(state),))
            with open(path, 'xb') as output:
                output.write(copy.serialize())
        finally:
            copy.close()
