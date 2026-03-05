"""Tests for SQLite persistent storage."""

import os
import tempfile

import pytest

from knowledge_graph import SQLiteStorage
from knowledge_graph.models import Link, Note, RelationshipType
from datetime import datetime, timezone


@pytest.fixture
def db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def storage(db_path):
    s = SQLiteStorage(db_path)
    yield s
    s.close()


def _make_note(id="n1", title="T", content="C", tags=None, metadata=None):
    return Note(
        id=id, title=title, content=content,
        tags=tags or [], metadata=metadata or {},
    )


def _make_link(id="l1", source_id="n1", target_id="n2", rel=RelationshipType.RELATED_TO):
    return Link(id=id, source_id=source_id, target_id=target_id, relationship=rel)


class TestNoteStorage:
    def test_save_and_load(self, storage):
        note = _make_note(tags=["a"], metadata={"k": "v"})
        storage.save_note(note)
        loaded = storage.load_note("n1")
        assert loaded.title == "T"
        assert loaded.tags == ["a"]
        assert loaded.metadata == {"k": "v"}

    def test_load_missing_returns_none(self, storage):
        assert storage.load_note("missing") is None

    def test_upsert_overwrites(self, storage):
        storage.save_note(_make_note())
        updated = _make_note(title="Updated")
        storage.save_note(updated)
        loaded = storage.load_note("n1")
        assert loaded.title == "Updated"

    def test_delete_note(self, storage):
        storage.save_note(_make_note())
        storage.delete_note("n1")
        assert storage.load_note("n1") is None

    def test_delete_note_cascades_links(self, storage):
        storage.save_note(_make_note("n1"))
        storage.save_note(_make_note("n2"))
        storage.save_link(_make_link("l1", "n1", "n2"))
        storage.delete_note("n1")
        assert storage.load_link("l1") is None

    def test_load_all_notes(self, storage):
        storage.save_note(_make_note("a"))
        storage.save_note(_make_note("b"))
        assert len(storage.load_all_notes()) == 2

    def test_search_notes_title(self, storage):
        storage.save_note(_make_note("n1", title="Python Guide"))
        storage.save_note(_make_note("n2", title="Java Guide"))
        results = storage.search_notes("python")
        assert len(results) == 1
        assert results[0].id == "n1"

    def test_search_notes_content(self, storage):
        storage.save_note(_make_note("n1", content="about loops"))
        storage.save_note(_make_note("n2", content="about classes"))
        results = storage.search_notes("loops")
        assert len(results) == 1

    def test_search_is_case_insensitive(self, storage):
        storage.save_note(_make_note("n1", title="UPPERCASE"))
        results = storage.search_notes("uppercase")
        assert len(results) == 1


class TestLinkStorage:
    def test_save_and_load(self, storage):
        storage.save_note(_make_note("n1"))
        storage.save_note(_make_note("n2"))
        link = _make_link()
        storage.save_link(link)
        loaded = storage.load_link("l1")
        assert loaded.relationship == RelationshipType.RELATED_TO

    def test_load_missing_returns_none(self, storage):
        assert storage.load_link("missing") is None

    def test_delete_link(self, storage):
        storage.save_note(_make_note("n1"))
        storage.save_note(_make_note("n2"))
        storage.save_link(_make_link())
        storage.delete_link("l1")
        assert storage.load_link("l1") is None

    def test_load_links_for_note(self, storage):
        storage.save_note(_make_note("n1"))
        storage.save_note(_make_note("n2"))
        storage.save_note(_make_note("n3"))
        storage.save_link(_make_link("l1", "n1", "n2"))
        storage.save_link(_make_link("l2", "n3", "n1"))
        links = storage.load_links_for_note("n1")
        assert len(links) == 2


class TestPersistence:
    def test_data_survives_reopen(self, db_path):
        s1 = SQLiteStorage(db_path)
        s1.save_note(_make_note())
        s1.close()
        s2 = SQLiteStorage(db_path)
        assert s2.load_note("n1") is not None
        s2.close()
