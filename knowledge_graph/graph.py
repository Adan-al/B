"""KnowledgeGraph — high-level API backed by SQLite storage."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from .models import Link, Note, RelationshipType
from .storage import SQLiteStorage


class KnowledgeGraph:
    """Manages notes and their relationships as a directed graph.

    All mutations are persisted automatically via SQLiteStorage.
    """

    def __init__(self, db_path: str = "knowledge_graph.db"):
        self._storage = SQLiteStorage(db_path)

    def close(self) -> None:
        self._storage.close()

    # ── Note CRUD ──────────────────────────────────────────────

    def create_note(
        self,
        title: str,
        content: str,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict] = None,
    ) -> Note:
        """Create a new note, persist it, and return it."""
        note_id = uuid.uuid4().hex[:12]
        note = Note(
            id=note_id,
            title=title,
            content=content,
            tags=tags or [],
            metadata=metadata or {},
        )
        self._storage.save_note(note)
        return note

    def get_note(self, note_id: str) -> Note:
        """Return a note by ID. Raises KeyError if not found."""
        note = self._storage.load_note(note_id)
        if note is None:
            raise KeyError(f"Note '{note_id}' not found")
        return note

    def update_note(
        self,
        note_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict] = None,
    ) -> Note:
        """Update fields of an existing note. Only provided fields are changed."""
        note = self.get_note(note_id)
        if title is not None:
            note.title = title
        if content is not None:
            note.content = content
        if tags is not None:
            note.tags = tags
        if metadata is not None:
            note.metadata = metadata
        note.updated_at = datetime.now(timezone.utc)
        self._storage.save_note(note)
        return note

    def delete_note(self, note_id: str) -> None:
        """Delete a note and all links that reference it."""
        if self._storage.load_note(note_id) is None:
            raise KeyError(f"Note '{note_id}' not found")
        self._storage.delete_note(note_id)

    def list_notes(self) -> list[Note]:
        """Return all notes, ordered by creation time (oldest first)."""
        return self._storage.load_all_notes()

    def search_notes(self, query: str) -> list[Note]:
        """Search notes by substring match in title or content (case-insensitive)."""
        return self._storage.search_notes(query)

    # ── Link CRUD ──────────────────────────────────────────────

    def create_link(
        self,
        source_id: str,
        target_id: str,
        relationship: RelationshipType,
    ) -> Link:
        """Create a directed link between two existing notes."""
        self.get_note(source_id)
        self.get_note(target_id)
        if source_id == target_id:
            raise ValueError("Cannot link a note to itself")
        for link in self._storage.load_links_for_note(source_id):
            if (
                link.source_id == source_id
                and link.target_id == target_id
                and link.relationship == relationship
            ):
                raise ValueError(
                    f"Link '{relationship.value}' already exists "
                    f"from '{source_id}' to '{target_id}'"
                )
        link_id = uuid.uuid4().hex[:12]
        link = Link(
            id=link_id,
            source_id=source_id,
            target_id=target_id,
            relationship=relationship,
        )
        self._storage.save_link(link)
        return link

    def get_link(self, link_id: str) -> Link:
        """Return a link by ID. Raises KeyError if not found."""
        link = self._storage.load_link(link_id)
        if link is None:
            raise KeyError(f"Link '{link_id}' not found")
        return link

    def update_link(
        self,
        link_id: str,
        relationship: RelationshipType,
    ) -> Link:
        """Change the relationship type of an existing link."""
        link = self.get_link(link_id)
        link.relationship = relationship
        self._storage.save_link(link)
        return link

    def delete_link(self, link_id: str) -> None:
        """Delete a link by ID."""
        if self._storage.load_link(link_id) is None:
            raise KeyError(f"Link '{link_id}' not found")
        self._storage.delete_link(link_id)

    # ── Query helpers ──────────────────────────────────────────

    def get_links_for_note(self, note_id: str) -> list[Link]:
        """Return all links where the note is either source or target."""
        self.get_note(note_id)
        return self._storage.load_links_for_note(note_id)

    def get_outgoing_links(self, note_id: str) -> list[Link]:
        """Return links originating from the given note."""
        self.get_note(note_id)
        return [
            link
            for link in self._storage.load_links_for_note(note_id)
            if link.source_id == note_id
        ]

    def get_incoming_links(self, note_id: str) -> list[Link]:
        """Return links pointing to the given note."""
        self.get_note(note_id)
        return [
            link
            for link in self._storage.load_links_for_note(note_id)
            if link.target_id == note_id
        ]

    def find_notes_by_tag(self, tag: str) -> list[Note]:
        """Return all notes that contain the given tag."""
        return [note for note in self._storage.load_all_notes() if tag in note.tags]

    def get_related_notes(self, note_id: str) -> list[Note]:
        """Return all notes directly connected to the given note."""
        links = self.get_links_for_note(note_id)
        related_ids = set()
        for link in links:
            if link.source_id == note_id:
                related_ids.add(link.target_id)
            else:
                related_ids.add(link.source_id)
        return [self.get_note(nid) for nid in related_ids]
