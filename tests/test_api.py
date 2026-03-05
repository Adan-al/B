"""Tests for the Flask REST API."""

import os
import tempfile

import pytest

from app import app as flask_app
from app import graph as app_graph
from knowledge_graph import KnowledgeGraph


@pytest.fixture
def client():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    # Replace the app-level graph with one using a temp DB
    import app as app_module
    original_graph = app_module.graph
    app_module.graph = KnowledgeGraph(db_path=path)
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as c:
        yield c
    app_module.graph.close()
    app_module.graph = original_graph
    os.unlink(path)


def _create_note(client, title="Test", content="Content", tags=None):
    data = {"title": title, "content": content}
    if tags:
        data["tags"] = tags
    resp = client.post("/api/notes", json=data)
    return resp


# ── Note API ───────────────────────────────────────────────────


class TestNoteEndpoints:
    def test_create_note(self, client):
        resp = _create_note(client, "My Note", "Hello world", tags=["demo"])
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["title"] == "My Note"
        assert data["tags"] == ["demo"]

    def test_create_note_validation(self, client):
        resp = client.post("/api/notes", json={"title": "", "content": ""})
        assert resp.status_code == 400

    def test_list_notes(self, client):
        _create_note(client, "A", "a")
        _create_note(client, "B", "b")
        resp = client.get("/api/notes")
        assert resp.status_code == 200
        assert len(resp.get_json()) == 2

    def test_get_note(self, client):
        note_id = _create_note(client).get_json()["id"]
        resp = client.get(f"/api/notes/{note_id}")
        assert resp.status_code == 200
        assert resp.get_json()["id"] == note_id

    def test_get_note_404(self, client):
        resp = client.get("/api/notes/nonexistent")
        assert resp.status_code == 404

    def test_update_note(self, client):
        note_id = _create_note(client).get_json()["id"]
        resp = client.put(f"/api/notes/{note_id}", json={"title": "Updated"})
        assert resp.status_code == 200
        assert resp.get_json()["title"] == "Updated"

    def test_update_note_404(self, client):
        resp = client.put("/api/notes/bad", json={"title": "X"})
        assert resp.status_code == 404

    def test_delete_note(self, client):
        note_id = _create_note(client).get_json()["id"]
        resp = client.delete(f"/api/notes/{note_id}")
        assert resp.status_code == 200
        assert client.get(f"/api/notes/{note_id}").status_code == 404

    def test_delete_note_404(self, client):
        resp = client.delete("/api/notes/bad")
        assert resp.status_code == 404


class TestSearchEndpoint:
    def test_search(self, client):
        _create_note(client, "Python Guide", "Learn python basics")
        _create_note(client, "Java Guide", "Learn java basics")
        resp = client.get("/api/notes/search?q=python")
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data) == 1
        assert data[0]["title"] == "Python Guide"

    def test_search_missing_query(self, client):
        resp = client.get("/api/notes/search")
        assert resp.status_code == 400

    def test_search_no_results(self, client):
        _create_note(client)
        resp = client.get("/api/notes/search?q=zzzzz")
        assert resp.status_code == 200
        assert resp.get_json() == []


# ── Link API ───────────────────────────────────────────────────


class TestLinkEndpoints:
    def _two_notes(self, client):
        a = _create_note(client, "A", "a").get_json()["id"]
        b = _create_note(client, "B", "b").get_json()["id"]
        return a, b

    def test_create_link(self, client):
        a, b = self._two_notes(client)
        resp = client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "related_to",
        })
        assert resp.status_code == 201
        assert resp.get_json()["source_id"] == a

    def test_create_link_validation(self, client):
        resp = client.post("/api/links", json={
            "source_id": "", "target_id": "", "relationship": "",
        })
        assert resp.status_code == 400

    def test_create_link_bad_relationship(self, client):
        a, b = self._two_notes(client)
        resp = client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "invalid",
        })
        assert resp.status_code == 400

    def test_create_duplicate_link(self, client):
        a, b = self._two_notes(client)
        client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "related_to",
        })
        resp = client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "related_to",
        })
        assert resp.status_code == 409

    def test_get_note_links(self, client):
        a, b = self._two_notes(client)
        client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "depends_on",
        })
        resp = client.get(f"/api/notes/{a}/links")
        assert resp.status_code == 200
        assert len(resp.get_json()) == 1

    def test_update_link(self, client):
        a, b = self._two_notes(client)
        link_id = client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "related_to",
        }).get_json()["id"]
        resp = client.put(f"/api/links/{link_id}", json={"relationship": "supports"})
        assert resp.status_code == 200
        assert resp.get_json()["relationship"] == "supports"

    def test_update_link_404(self, client):
        resp = client.put("/api/links/bad", json={"relationship": "supports"})
        assert resp.status_code == 404

    def test_delete_link(self, client):
        a, b = self._two_notes(client)
        link_id = client.post("/api/links", json={
            "source_id": a, "target_id": b, "relationship": "related_to",
        }).get_json()["id"]
        resp = client.delete(f"/api/links/{link_id}")
        assert resp.status_code == 200

    def test_delete_link_404(self, client):
        resp = client.delete("/api/links/bad")
        assert resp.status_code == 404
