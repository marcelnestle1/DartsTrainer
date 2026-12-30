"""SQLite-backed persistence for training sessions, visits, and throws."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Iterator

from darts_trainer.models import Session, Throw, Visit, parse_date_to_iso


class SqliteSessionRepository:
    """Stores and loads darts training sessions in a local SQLite database."""

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = str(db_path)
        self._memory_conn: sqlite3.Connection | None = None
        if self._db_path == ":memory:":
            self._memory_conn = sqlite3.connect(":memory:")
            self._memory_conn.row_factory = sqlite3.Row
            self._memory_conn.execute("PRAGMA foreign_keys = ON")
        else:
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._memory_conn is not None:
            with self._memory_conn:
                yield self._memory_conn
            return

        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    session_date TEXT NOT NULL,
                    session_time TEXT NOT NULL DEFAULT '00:00:00',
                    session_type TEXT NOT NULL DEFAULT 'Freies Training',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS visits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    visit_order INTEGER NOT NULL,
                    darts_count INTEGER NOT NULL,
                    score INTEGER NOT NULL,
                    notation TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS throws (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    visit_id INTEGER,
                    throw_order INTEGER NOT NULL,
                    notation TEXT NOT NULL,
                    segment INTEGER,
                    multiplier INTEGER,
                    score INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    x_mm REAL,
                    y_mm REAL,
                    FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE,
                    FOREIGN KEY (visit_id) REFERENCES visits (id) ON DELETE CASCADE
                );
                """
            )

            session_columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "session_type" not in session_columns:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN session_type TEXT NOT NULL DEFAULT 'Freies Training'"
                )
            if "session_time" not in session_columns:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN session_time TEXT NOT NULL DEFAULT '00:00:00'"
                )

            columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(throws)").fetchall()
            }
            if "visit_id" not in columns:
                conn.execute(
                    "ALTER TABLE throws ADD COLUMN visit_id INTEGER REFERENCES visits (id) ON DELETE CASCADE"
                )
            if "x_mm" not in columns:
                conn.execute("ALTER TABLE throws ADD COLUMN x_mm REAL")
            if "y_mm" not in columns:
                conn.execute("ALTER TABLE throws ADD COLUMN y_mm REAL")

    def save_session(self, session: Session) -> Session:
        """Insert or update a session along with all visits and throws."""
        clean_name = session.name.strip()
        if not clean_name:
            raise ValueError("Session-Name darf nicht leer sein.")
        iso_date = parse_date_to_iso(session.session_date)

        clean_type = session.session_type.strip() or "Freies Training"
        clean_time = session.session_time.strip() or datetime.now().strftime("%H:%M:%S")
        session.name = clean_name
        session.session_date = iso_date
        session.session_time = clean_time
        session.session_type = clean_type
        created_at_iso = session.created_at.isoformat()

        with self._connect() as conn:
            if session.id is None:
                cursor = conn.execute(
                    """
                    INSERT INTO sessions (name, session_date, session_time, session_type, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        session.name,
                        session.session_date,
                        session.session_time,
                        session.session_type,
                        created_at_iso,
                    ),
                )
                session.id = int(cursor.lastrowid)
            else:
                conn.execute(
                    """
                    UPDATE sessions
                    SET name = ?, session_date = ?, session_time = ?, session_type = ?
                    WHERE id = ?
                    """,
                    (
                        session.name,
                        session.session_date,
                        session.session_time,
                        session.session_type,
                        session.id,
                    ),
                )
                conn.execute("DELETE FROM throws WHERE session_id = ?", (session.id,))
                conn.execute("DELETE FROM visits WHERE session_id = ?", (session.id,))

            throw_order = 1
            for visit_order, visit in enumerate(session.visits, start=1):
                visit_cursor = conn.execute(
                    """
                    INSERT INTO visits (
                        session_id, visit_order, darts_count, score, notation, timestamp
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session.id,
                        visit_order,
                        visit.darts_count,
                        visit.score,
                        visit.notation,
                        visit.timestamp.isoformat(),
                    ),
                )
                visit_id = int(visit_cursor.lastrowid)

                if visit.throws:
                    throw_rows = []
                    for throw in visit.throws:
                        throw_rows.append(
                            (
                                session.id,
                                visit_id,
                                throw_order,
                                throw.notation,
                                throw.segment,
                                throw.multiplier,
                                throw.score,
                                throw.timestamp.isoformat(),
                                throw.x_mm,
                                throw.y_mm,
                            )
                        )
                        throw_order += 1

                    conn.executemany(
                        """
                        INSERT INTO throws (
                            session_id, visit_id, throw_order, notation, segment, multiplier, score, timestamp, x_mm, y_mm
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        throw_rows,
                    )

        return session

    def list_sessions(self) -> list[Session]:
        """Return all persisted sessions ordered by date and ID descending."""
        with self._connect() as conn:
            session_rows = conn.execute(
                """
                SELECT id, name, session_date, session_time, session_type, created_at
                FROM sessions
                ORDER BY session_date DESC, session_time DESC, id DESC
                """
            ).fetchall()

            visit_rows = conn.execute(
                """
                SELECT id, session_id, darts_count, score, notation, timestamp
                FROM visits
                ORDER BY session_id ASC, visit_order ASC
                """
            ).fetchall()

            throw_rows = conn.execute(
                """
                SELECT session_id, visit_id, notation, segment, multiplier, score, timestamp, x_mm, y_mm
                FROM throws
                ORDER BY session_id ASC, throw_order ASC
                """
            ).fetchall()

        throws_by_visit: dict[int, list[Throw]] = {}
        legacy_throws_by_session: dict[int, list[Throw]] = {}
        for row in throw_rows:
            throw = Throw(
                segment=row["segment"],
                multiplier=row["multiplier"],
                score=row["score"],
                notation=row["notation"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
                x_mm=row["x_mm"],
                y_mm=row["y_mm"],
            )
            visit_id = row["visit_id"]
            if visit_id is None:
                legacy_throws_by_session.setdefault(int(row["session_id"]), []).append(throw)
            else:
                throws_by_visit.setdefault(int(visit_id), []).append(throw)

        visits_by_session: dict[int, list[Visit]] = {}
        for row in visit_rows:
            visit_id = int(row["id"])
            session_id = int(row["session_id"])
            visit_throws = tuple(throws_by_visit.get(visit_id, ()))
            visit_score = int(row["score"])
            raw_notation = row["notation"]
            if not visit_throws and raw_notation == f"Gesamt ({visit_score})":
                raw_notation = str(visit_score)
            visit = Visit(
                throws=visit_throws,
                score=visit_score,
                darts_count=int(row["darts_count"]),
                notation=raw_notation,
                timestamp=datetime.fromisoformat(row["timestamp"]),
            )
            visits_by_session.setdefault(session_id, []).append(visit)

        sessions: list[Session] = []
        for row in session_rows:
            session_id = int(row["id"])
            visits = visits_by_session.get(session_id)
            if visits is None and session_id in legacy_throws_by_session:
                visits = [
                    Visit.from_throws((throw,))
                    for throw in legacy_throws_by_session[session_id]
                ]
            sessions.append(
                Session(
                    id=session_id,
                    name=row["name"],
                    session_date=row["session_date"],
                    session_time=row["session_time"],
                    session_type=row["session_type"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    visits=visits or [],
                )
            )
        return sessions

    def delete_session(self, session_id: int) -> None:
        """Delete a session and its visits/throws by session ID."""
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
