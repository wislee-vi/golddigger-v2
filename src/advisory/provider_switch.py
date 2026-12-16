"""Research-only advisory switch. Output never authorizes any action."""
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field

PROVIDERS = ("claude", "chatgpt")

class Unavailable(RuntimeError): pass
class ReplayForbidden(RuntimeError): pass

@dataclass(frozen=True)
class Ticket:
    job_id: int
    provider: str
    prompt: str

@dataclass(frozen=True)
class Advice:
    provider: str
    text: str
    authoritative: bool = field(default=False, init=False)

def _check(provider):
    if provider not in PROVIDERS:
        raise ValueError("unknown provider")

class AdvisorySwitch:
    def __init__(self, path, *, verify_owner, replay):
        if str(path) in ("", ":memory:") or type(replay) is not bool:
            raise ValueError("need a database file and a boolean replay flag")
        self._path, self._verify, self._replay = path, verify_owner, replay
        if replay:
            return  # replay must not initialize or mutate an advisory database
        with self._tx() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS provider(
                name TEXT PRIMARY KEY, enabled INTEGER NOT NULL,
                generation INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS job(
                id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL,
                generation INTEGER NOT NULL, status TEXT NOT NULL,
                prompt TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS audit(
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT NOT NULL,
                provider TEXT NOT NULL, requested INTEGER NOT NULL,
                generation INTEGER NOT NULL, affected INTEGER NOT NULL)""")
            for name in PROVIDERS:
                db.execute("INSERT OR IGNORE INTO provider VALUES(?,0,0)", (name,))

    @contextmanager
    def _tx(self):
        db = sqlite3.connect(self._path, timeout=5, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")  # serializes all writers
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
        finally:
            db.close()

    def _live(self):
        if self._replay:
            raise ReplayForbidden("no advisory activity during replay")

    def _enabled_generation(self, db, provider):
        enabled, generation = db.execute(
            "SELECT enabled, generation FROM provider WHERE name=?",
            (provider,)).fetchone()
        if enabled != 1:
            raise Unavailable(provider)  # never substitute another provider
        return generation

    def set_enabled(self, credential, provider, enabled):
        self._live()
        _check(provider)
        if type(enabled) is not bool:
            raise ValueError("enabled must be bool")
        try:
            allowed = self._verify(credential) is True
        except Exception:
            allowed = False  # fail closed
        with self._tx() as db:
            old, generation = db.execute(
                "SELECT enabled, generation FROM provider WHERE name=?",
                (provider,)).fetchone()
            action, affected = "denied", 0
            if allowed:
                action = "noop" if old == int(enabled) else "set"
            if action == "set":
                generation += 1
                db.execute(
                    "UPDATE provider SET enabled=?, generation=? WHERE name=?",
                    (int(enabled), generation, provider))
                if not enabled:
                    affected = db.execute("""UPDATE job SET status=
                        CASE status WHEN 'queued' THEN 'cancelled'
                        ELSE 'abandoned' END, prompt=''
                        WHERE provider=? AND status IN ('queued','handed_off')""",
                        (provider,)).rowcount
            db.execute("""INSERT INTO audit
                (action,provider,requested,generation,affected)
                VALUES(?,?,?,?,?)""",
                (action, provider, int(enabled), generation, affected))
        if not allowed:  # raise after the denial record has committed
            raise PermissionError("owner verification failed")

    def status(self):
        with self._tx() as db:
            rows = db.execute("SELECT name, enabled FROM provider").fetchall()
        return {n: "available" if e == 1 else "unavailable" for n, e in rows}

    def submit(self, provider, prompt):
        self._live()
        _check(provider)
        if type(prompt) is not str or not prompt.strip() or len(prompt.encode()) > 8192:
            raise ValueError("advisory payload must be nonempty and at most 8 KiB")
        with self._tx() as db:
            generation = self._enabled_generation(db, provider)
            return db.execute(
                "INSERT INTO job(provider,generation,status,prompt) "
                "VALUES(?,?,'queued',?)",
                (provider, generation, prompt)).lastrowid

    def claim(self, provider):
        self._live()
        _check(provider)
        with self._tx() as db:
            generation = self._enabled_generation(db, provider)
            row = db.execute(
                "SELECT id, prompt FROM job WHERE provider=? AND generation=? "
                "AND status='queued' ORDER BY id LIMIT 1",
                (provider, generation)).fetchone()
            if row is None:
                return None
            db.execute("UPDATE job SET status='handed_off' WHERE id=?", (row[0],))
        return Ticket(row[0], provider, row[1])

    def complete(self, job_id, reply):
        """Return Advice, or None if the reply is stale or duplicate."""
        self._live()
        if not isinstance(reply, str):
            raise ValueError("reply must be str")
        with self._tx() as db:
            row = db.execute("""SELECT j.provider FROM job j
                JOIN provider p ON p.name=j.provider
                WHERE j.id=? AND j.status='handed_off' AND p.enabled=1
                AND j.generation=p.generation""", (job_id,)).fetchone()
            if row is None:
                return None
            db.execute("UPDATE job SET status='done', prompt='' WHERE id=?", (job_id,))
        return Advice(row[0], reply)

