"""Tests for the KnowledgeGraph high-level API (mirrors original test_knowledge_graph.py)."""

import os
import tempfile

import pytest

from knowledge_graph import KnowledgeGraph, RelationshipType


@pytest.fixture
def db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def graph(db_path):
    g = KnowledgeGraph(db_path=db_path)
    yield g
    g.close()


@pytest.fixture
def sample_notes(graph):
    a = graph.create_note("Python Basics", "Variables, loops, functions", tags=["python", "beginner"])
    b = graph.create_note("Data Structures", "Lists, dicts, sets", tags=["python", "ds"])
    c = graph.create_note("Algorithms", "Sorting, searching", tags=["cs", "ds"])
    return a, b, c


# ── Note CRUD ──────────────────────────────────────────────────


class TestCreateNote:
    def test_creates_note_with_required_fields(self, graph):
        note = graph.create_note("Title", "Content")
        assert note.title == "Title"
        assert note.content == "Content"
        assert isinstance(note.id, str) and len(note.id) == 12

    def test_creates_note_with_tags_and_metadata(self, graph):
        note = graph.create_note("T", "C", tags=["a", "b"], metadata={"key": "val"})
        assert note.tags == ["a", "b"]
        assert note.metadata == {"key": "val"}

    def test_defaults_to_empty_tags_and_metadata(self, graph):
        note = graph.create_note("T", "C")
        assert note.tags == []
        assert note.metadata == {}

    def test_unique_ids(self, graph):
        ids = {graph.create_note("T", "C").id for _ in range(50)}
        assert len(ids) == 50


class TestGetNote:
    def test_returns_existing_note(self, graph):
        created = graph.create_note("T", "C")
        fetched = graph.get_note(created.id)
        assert fetched.id == created.id
        assert fetched.title == created.title

    def test_raises_on_missing_id(self, graph):
        with pytest.raises(KeyError, match="not found"):
            graph.get_note("nonexistent")


class TestUpdateNote:
    def test_updates_title(self, graph):
        note = graph.create_note("Old", "Content")
        updated = graph.update_note(note.id, title="New")
        assert updated.title == "New"
        assert updated.content == "Content"

    def test_updates_content(self, graph):
        note = graph.create_note("T", "Old")
        graph.update_note(note.id, content="New")
        fetched = graph.get_note(note.id)
        assert fetched.content == "New"

    def test_updates_tags_and_metadata(self, graph):
        note = graph.create_note("T", "C", tags=["old"])
        graph.update_note(note.id, tags=["new"], metadata={"k": "v"})
        fetched = graph.get_note(note.id)
        assert fetched.tags == ["new"]
        assert fetched.metadata == {"k": "v"}

    def test_updates_timestamp(self, graph):
        note = graph.create_note("T", "C")
        old_updated = note.updated_at
        graph.update_note(note.id, title="Changed")
        fetched = graph.get_note(note.id)
        assert fetched.updated_at >= old_updated

    def test_raises_on_missing_id(self, graph):
        with pytest.raises(KeyError):
            graph.update_note("bad_id", title="X")


class TestDeleteNote:
    def test_removes_note(self, graph, sample_notes):
        a, _, _ = sample_notes
        graph.delete_note(a.id)
        with pytest.raises(KeyError):
            graph.get_note(a.id)

    def test_removes_associated_links(self, graph, sample_notes):
        a, b, _ = sample_notes
        link = graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        graph.delete_note(a.id)
        with pytest.raises(KeyError):
            graph.get_link(link.id)

    def test_raises_on_missing_id(self, graph):
        with pytest.raises(KeyError, match="not found"):
            graph.delete_note("bad_id")


class TestListNotes:
    def test_empty_graph(self, graph):
        assert graph.list_notes() == []

    def test_returns_all_notes_sorted(self, graph, sample_notes):
        a, b, c = sample_notes
        result = graph.list_notes()
        assert [n.id for n in result] == [a.id, b.id, c.id]


# ── Search ─────────────────────────────────────────────────────


class TestSearchNotes:
    def test_search_by_title(self, graph, sample_notes):
        results = graph.search_notes("Python")
        assert len(results) == 1
        assert results[0].title == "Python Basics"

    def test_search_by_content(self, graph, sample_notes):
        results = graph.search_notes("Sorting")
        assert len(results) == 1

    def test_case_insensitive(self, graph, sample_notes):
        results = graph.search_notes("python")
        assert len(results) == 1

    def test_partial_match(self, graph, sample_notes):
        results = graph.search_notes("loop")
        assert len(results) == 1

    def test_no_results(self, graph, sample_notes):
        assert graph.search_notes("nonexistent") == []


# ── Link CRUD ──────────────────────────────────────────────────


class TestCreateLink:
    def test_creates_link(self, graph, sample_notes):
        a, b, _ = sample_notes
        link = graph.create_link(a.id, b.id, RelationshipType.DEPENDS_ON)
        assert link.source_id == a.id
        assert link.target_id == b.id
        assert link.relationship == RelationshipType.DEPENDS_ON

    def test_rejects_self_link(self, graph, sample_notes):
        a, _, _ = sample_notes
        with pytest.raises(ValueError, match="itself"):
            graph.create_link(a.id, a.id, RelationshipType.RELATED_TO)

    def test_rejects_duplicate_link(self, graph, sample_notes):
        a, b, _ = sample_notes
        graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        with pytest.raises(ValueError, match="already exists"):
            graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)

    def test_allows_different_relationship_same_pair(self, graph, sample_notes):
        a, b, _ = sample_notes
        l1 = graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        l2 = graph.create_link(a.id, b.id, RelationshipType.SUPPORTS)
        assert l1.id != l2.id

    def test_raises_on_missing_source(self, graph, sample_notes):
        _, b, _ = sample_notes
        with pytest.raises(KeyError):
            graph.create_link("bad", b.id, RelationshipType.RELATED_TO)

    def test_raises_on_missing_target(self, graph, sample_notes):
        a, _, _ = sample_notes
        with pytest.raises(KeyError):
            graph.create_link(a.id, "bad", RelationshipType.RELATED_TO)


class TestGetLink:
    def test_returns_existing_link(self, graph, sample_notes):
        a, b, _ = sample_notes
        created = graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        fetched = graph.get_link(created.id)
        assert fetched.id == created.id

    def test_raises_on_missing_id(self, graph):
        with pytest.raises(KeyError, match="not found"):
            graph.get_link("bad")


class TestUpdateLink:
    def test_changes_relationship(self, graph, sample_notes):
        a, b, _ = sample_notes
        link = graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        graph.update_link(link.id, RelationshipType.DEPENDS_ON)
        fetched = graph.get_link(link.id)
        assert fetched.relationship == RelationshipType.DEPENDS_ON

    def test_raises_on_missing_id(self, graph):
        with pytest.raises(KeyError):
            graph.update_link("bad", RelationshipType.SUPPORTS)


class TestDeleteLink:
    def test_removes_link(self, graph, sample_notes):
        a, b, _ = sample_notes
        link = graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        graph.delete_link(link.id)
        with pytest.raises(KeyError):
            graph.get_link(link.id)

    def test_raises_on_missing_id(self, graph):
        with pytest.raises(KeyError, match="not found"):
            graph.delete_link("bad")


# ── Query helpers ──────────────────────────────────────────────


class TestGetLinksForNote:
    def test_returns_all_connected_links(self, graph, sample_notes):
        a, b, c = sample_notes
        graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        graph.create_link(c.id, a.id, RelationshipType.SUPPORTS)
        links = graph.get_links_for_note(a.id)
        assert len(links) == 2

    def test_empty_when_no_links(self, graph, sample_notes):
        a, _, _ = sample_notes
        assert graph.get_links_for_note(a.id) == []


class TestOutgoingIncomingLinks:
    def test_outgoing(self, graph, sample_notes):
        a, b, c = sample_notes
        graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        graph.create_link(a.id, c.id, RelationshipType.DEPENDS_ON)
        graph.create_link(c.id, a.id, RelationshipType.SUPPORTS)
        assert len(graph.get_outgoing_links(a.id)) == 2

    def test_incoming(self, graph, sample_notes):
        a, b, c = sample_notes
        graph.create_link(b.id, a.id, RelationshipType.RELATED_TO)
        graph.create_link(c.id, a.id, RelationshipType.SUPPORTS)
        assert len(graph.get_incoming_links(a.id)) == 2


class TestFindNotesByTag:
    def test_finds_matching_notes(self, graph, sample_notes):
        results = graph.find_notes_by_tag("python")
        assert len(results) == 2

    def test_returns_empty_for_unknown_tag(self, graph, sample_notes):
        assert graph.find_notes_by_tag("nonexistent") == []


class TestGetRelatedNotes:
    def test_returns_connected_notes(self, graph, sample_notes):
        a, b, c = sample_notes
        graph.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        graph.create_link(c.id, a.id, RelationshipType.SUPPORTS)
        related = graph.get_related_notes(a.id)
        related_ids = {n.id for n in related}
        assert related_ids == {b.id, c.id}

    def test_empty_when_isolated(self, graph, sample_notes):
        _, _, c = sample_notes
        assert graph.get_related_notes(c.id) == []


# ── Persistence ────────────────────────────────────────────────


class TestPersistence:
    def test_notes_survive_reopen(self, db_path):
        g1 = KnowledgeGraph(db_path=db_path)
        g1.create_note("Persistent", "Data")
        g1.close()

        g2 = KnowledgeGraph(db_path=db_path)
        notes = g2.list_notes()
        assert len(notes) == 1
        assert notes[0].title == "Persistent"
        g2.close()

    def test_links_survive_reopen(self, db_path):
        g1 = KnowledgeGraph(db_path=db_path)
        a = g1.create_note("A", "a")
        b = g1.create_note("B", "b")
        link = g1.create_link(a.id, b.id, RelationshipType.RELATED_TO)
        g1.close()

        g2 = KnowledgeGraph(db_path=db_path)
        fetched = g2.get_link(link.id)
        assert fetched.source_id == a.id
        g2.close()
