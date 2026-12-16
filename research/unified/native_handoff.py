"""Native GoldDigger shadow replay with the handoff's append-only journal invariant."""
from causal_shadow import CausalShadow
from neural_fabric import Journal

TRIGGERS = {
    "gdv2_events_no_update": (
        "CREATE TRIGGER gdv2_events_no_update BEFORE UPDATE ON events "
        "BEGIN SELECT RAISE(ABORT, 'append-only research journal'); END"
    ),
    "gdv2_events_no_delete": (
        "CREATE TRIGGER gdv2_events_no_delete BEFORE DELETE ON events "
        "BEGIN SELECT RAISE(ABORT, 'append-only research journal'); END"
    ),
}

class ProtectedJournal(Journal):
    """Database guard against accidental mutation, not a database-access boundary."""
    def __init__(self, path=":memory:", max_events=100000):
        super().__init__(path, max_events)
        try:
            self.db.execute("PRAGMA recursive_triggers=ON")  # SQLite REPLACE deletes a row.
            if self.db.execute("PRAGMA recursive_triggers").fetchone() != (1,):
                raise ValueError("recursive triggers required")
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                for name, ddl in TRIGGERS.items():
                    row = self.db.execute(
                        "SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (name,)
                    ).fetchone()
                    if row is None:
                        self.db.execute(ddl)
                    elif row != (ddl,):
                        raise ValueError("append-only trigger mismatch")
        except BaseException:
            self.close()
            raise

def research_replay(path=":memory:", *, max_events=100000):
    """Return the unchanged native replay engine, plus its guarded research journal."""
    journal = ProtectedJournal(path, max_events)
    return CausalShadow(journal), journal

