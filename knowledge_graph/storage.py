"""SQLite persistent storage backend for the Knowledge Graph."""

import json
import sqlite3
from datetime import datetime, timezone
from typing import Optional

from .models import Link, Note, RelationshipType

_ISO_FMT = "%Y-%m-%dT%H:%M:%S.%f+00:00"


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _dt_to_str(dt: datetime) -> str:
    return dt.strftime(_ISO_FMT)


def _str_to_dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


class SQLiteStorage:
    """Persistent storage for notes and links using SQLite."""

    def __init__(self, db_path: str = "knowledge_graph.db"):
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._create_tables()

    def _create_tables(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id       TEXT PRIMARY KEY,
                title    TEXT NOT NULL,
                content  TEXT NOT NULL,
                tags     TEXT NOT NULL DEFAULT '[]',
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS links (
                id           TEXT PRIMARY KEY,
                source_id    TEXT NOT NULL REFERENCES notes(id),
                target_id    TEXT NOT NULL REFERENCES notes(id),
                relationship TEXT NOT NULL,
                created_at   TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # ── Note persistence ───────────────────────────────────────

    def save_note(self, note: Note) -> None:
        self._conn.execute(
            """
            INSERT INTO notes (id, title, content, tags, metadata, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                content=excluded.content,
                tags=excluded.tags,
                metadata=excluded.metadata,
                updated_at=excluded.updated_at
            """,
            (
                note.id,
                note.title,
                note.content,
                json.dumps(note.tags),
                json.dumps(note.metadata),
                _dt_to_str(note.created_at),
                _dt_to_str(note.updated_at),
            ),
        )
        self._conn.commit()

    def load_note(self, note_id: str) -> Optional[Note]:
        row = self._conn.execute(
            "SELECT id, title, content, tags, metadata, created_at, updated_at "
            "FROM notes WHERE id = ?",
            (note_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_note(row)

    def delete_note(self, note_id: str) -> None:
        self._conn.execute("DELETE FROM links WHERE source_id = ? OR target_id = ?", (note_id, note_id))
        self._conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self._conn.commit()

    def load_all_notes(self) -> list[Note]:
        rows = self._conn.execute(
            "SELECT id, title, content, tags, metadata, created_at, updated_at "
            "FROM notes ORDER BY created_at"
        ).fetchall()
        return [self._row_to_note(r) for r in rows]

    def search_notes(self, query: str) -> list[Note]:
        """Search notes by substring match in title or content (case-insensitive)."""
        pattern = f"%{query}%"
        rows = self._conn.execute(
            "SELECT id, title, content, tags, metadata, created_at, updated_at "
            "FROM notes WHERE title LIKE ? OR content LIKE ? ORDER BY created_at",
            (pattern, pattern),
        ).fetchall()
        return [self._row_to_note(r) for r in rows]

    # ── Link persistence ───────────────────────────────────────

    def save_link(self, link: Link) -> None:
        self._conn.execute(
            """
            INSERT INTO links (id, source_id, target_id, relationship, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                relationship=excluded.relationship
            """,
            (
                link.id,
                link.source_id,
                link.target_id,
                link.relationship.value,
                _dt_to_str(link.created_at),
            ),
        )
        self._conn.commit()

    def load_link(self, link_id: str) -> Optional[Link]:
        row = self._conn.execute(
            "SELECT id, source_id, target_id, relationship, created_at "
            "FROM links WHERE id = ?",
            (link_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_link(row)

    def delete_link(self, link_id: str) -> None:
        self._conn.execute("DELETE FROM links WHERE id = ?", (link_id,))
        self._conn.commit()

    def load_links_for_note(self, note_id: str) -> list[Link]:
        rows = self._conn.execute(
            "SELECT id, source_id, target_id, relationship, created_at "
            "FROM links WHERE source_id = ? OR target_id = ?",
            (note_id, note_id),
        ).fetchall()
        return [self._row_to_link(r) for r in rows]

    def load_all_links(self) -> list[Link]:
        rows = self._conn.execute(
            "SELECT id, source_id, target_id, relationship, created_at FROM links"
        ).fetchall()
        return [self._row_to_link(r) for r in rows]

    # ── Helpers ────────────────────────────────────────────────

    @staticmethod
    def _row_to_note(row: tuple) -> Note:
        return Note(
            id=row[0],
            title=row[1],
            content=row[2],
            tags=json.loads(row[3]),
            metadata=json.loads(row[4]),
            created_at=_str_to_dt(row[5]),
            updated_at=_str_to_dt(row[6]),
        )

    @staticmethod
    def _row_to_link(row: tuple) -> Link:
        return Link(
            id=row[0],
            source_id=row[1],
            target_id=row[2],
            relationship=RelationshipType(row[3]),
            created_at=_str_to_dt(row[4]),
        )
