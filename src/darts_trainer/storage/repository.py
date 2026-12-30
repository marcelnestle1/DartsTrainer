"""Repository interfaces and starter in-memory implementation."""

from __future__ import annotations

from typing import Protocol

from darts_trainer.models import Session


class SessionRepository(Protocol):
    """Protocol for storing and retrieving training sessions."""

    def list_sessions(self) -> list[Session]:
        """Return all saved sessions, newest first."""

    def save_session(self, session: Session) -> Session:
        """Persist or update a session and return it."""

    def delete_session(self, session_id: int) -> None:
        """Delete a persisted session by its ID."""


class InMemorySessionRepository:
    """Simple in-memory session store for tests and lightweight usage."""

    def __init__(self) -> None:
        self._sessions: list[Session] = []
        self._next_id = 1

    def list_sessions(self) -> list[Session]:
        """Return sessions ordered by date, time, and ID descending."""
        return sorted(
            self._sessions,
            key=lambda s: (s.session_date, s.session_time, s.id or 0),
            reverse=True,
        )

    def save_session(self, session: Session) -> Session:
        """Store or update a session in memory."""
        if not session.name.strip():
            raise ValueError("Session-Name darf nicht leer sein.")
        if session.id is None:
            session.id = self._next_id
            self._next_id += 1
            self._sessions.append(session)
        else:
            for idx, existing in enumerate(self._sessions):
                if existing.id == session.id:
                    self._sessions[idx] = session
                    break
            else:
                self._sessions.append(session)
        return session

    def delete_session(self, session_id: int) -> None:
        """Delete a session by ID if present."""
        self._sessions = [s for s in self._sessions if s.id != session_id]
