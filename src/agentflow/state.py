"""SQLite snapshots, owner-scoped reads, and atomic run claims."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from time import time
from uuid import uuid4

LEASE_SECONDS = 90


class StateConflict(RuntimeError):
    """The run is unavailable or its state changed."""


class Journal:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, state TEXT NOT NULL,
                    lease TEXT, lease_until REAL
                );
                CREATE TABLE IF NOT EXISTS events (
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    sequence INTEGER NOT NULL, event TEXT NOT NULL,
                    PRIMARY KEY (run_id, sequence)
                );
            """)

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create(self, owner: str, max_steps: int) -> dict:
        state = {
            "run_id": uuid4().hex, "status": "pending", "max_steps": max_steps,
            "plan": None, "trace": [], "approval": None, "attempts": {},
            "created_at": time(), "finished_at": None,
            "planning_attempts": 0, "model_usage": None, "duration_ms": 0.0,
            "answer": "No steps completed.", "error": None,
        }
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO runs (id, owner, state) VALUES (?, ?, ?)",
                (state["run_id"], owner, json.dumps(state)),
            )
            self._event(connection, state["run_id"], "created", {})
        return state

    def get(self, owner: str, run_id: str) -> dict | None:
        with self.connection() as connection:
            connection.execute("BEGIN")
            row = connection.execute("SELECT state FROM runs WHERE id=? AND owner=?", (run_id, owner)).fetchone()
            if row is None:
                return None
            state = json.loads(row[0])
            state["events"] = [
                json.loads(value) for value, in connection.execute(
                    "SELECT event FROM events WHERE run_id=? ORDER BY sequence", (run_id,),
                )
            ]
        return state

    def claim(self, owner: str, run_id: str, statuses: set[str]) -> tuple[dict, str]:
        token = uuid4().hex
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT state, lease_until FROM runs WHERE id=? AND owner=?", (run_id, owner),
            ).fetchone()
            if row is None:
                raise StateConflict("Run is unavailable.")
            state, expiry = json.loads(row[0]), row[1]
            if state["status"] not in statuses or expiry is not None and expiry > time():
                raise StateConflict("Run state changed or another worker owns the lease.")
            connection.execute(
                "UPDATE runs SET lease=?, lease_until=? WHERE id=?",
                (token, time() + LEASE_SECONDS, run_id),
            )
        return state, token

    def save(self, state: dict, token: str, kind: str, *, release: bool = False, **details) -> None:
        with self.connection() as connection:
            changed = connection.execute(
                "UPDATE runs SET state=?, lease=?, lease_until=? WHERE id=? AND lease=? AND lease_until>?",
                (json.dumps(state, allow_nan=False), None if release else token,
                 None if release else time() + LEASE_SECONDS, state["run_id"], token, time()),
            )
            if changed.rowcount != 1:
                raise StateConflict("Run lease was lost.")
            self._event(connection, state["run_id"], kind, details)

    @staticmethod
    def _event(connection, run_id: str, kind: str, details: dict) -> None:
        sequence = connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM events WHERE run_id=?", (run_id,),
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO events VALUES (?, ?, ?)", (run_id, sequence, json.dumps({
                "sequence": sequence, "timestamp": time(), "kind": kind, **details,
            }, allow_nan=False)),
        )
