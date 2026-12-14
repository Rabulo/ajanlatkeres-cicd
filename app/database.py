"""SQLite adattárolás. Az adatbázisfájl helyét a DATABASE_PATH környezeti változó adja meg."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from app.rules import Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    description TEXT NOT NULL,
    status      TEXT NOT NULL,
    created_at  TEXT NOT NULL
)
"""


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Kapcsolat egy művelethez: siker esetén ment, hiba esetén visszavon, a végén lezár."""
    connection = sqlite3.connect(os.environ.get("DATABASE_PATH", "ajanlatkeresek.db"))
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init() -> None:
    with connect() as db:
        db.execute(SCHEMA)


def create(name: str, email: str, description: str) -> dict:
    created_at = datetime.now(UTC).isoformat(timespec="seconds")
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO requests (name, email, description, status, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, email, description, Status.NEW, created_at),
        )
        request_id = cursor.lastrowid
    return get(request_id)


def get(request_id: int) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()
    return dict(row) if row else None


def list_all(status: Status | None = None) -> list[dict]:
    query, params = "SELECT * FROM requests", ()
    if status is not None:
        query, params = query + " WHERE status = ?", (status,)
    with connect() as db:
        rows = db.execute(query + " ORDER BY id DESC", params).fetchall()
    return [dict(row) for row in rows]


def set_status(request_id: int, current: Status, target: Status) -> bool:
    """Csak akkor ír, ha az állapot közben nem változott meg. Hamis, ha nem történt módosítás."""
    with connect() as db:
        cursor = db.execute(
            "UPDATE requests SET status = ? WHERE id = ? AND status = ?",
            (target, request_id, current),
        )
    return cursor.rowcount == 1


def delete(request_id: int) -> None:
    with connect() as db:
        db.execute("DELETE FROM requests WHERE id = ?", (request_id,))
