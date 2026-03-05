# Personal Knowledge Graph

A note-taking system with relationship linking, persistent storage, and a web interface. Create notes, tag them, link them together with typed relationships, and search across everything.

## Features

- **Note management** -- Create, read, update, and delete notes with titles, content, tags, and arbitrary JSON metadata.
- **Relationship linking** -- Connect notes with directional relationships: `related_to`, `depends_on`, or `supports`. Edit or remove links at any time.
- **Content search** -- Find notes by substring match in title or content (case-insensitive).
- **Tag filtering** -- Filter the note list by clicking any tag.
- **Persistent storage** -- All data is stored in a local SQLite database (`knowledge_graph.db`) and survives restarts.
- **Web UI** -- Three-panel interface with note list, detail/edit view, and link management. Toast notifications, inline editing, and stats dashboard.
- **REST API** -- Full CRUD endpoints for notes and links, suitable for scripting or integration.

## Project Structure

```
knowledge_graph/            Python package
  __init__.py               Public exports
  models.py                 Note, Link, RelationshipType dataclasses
  storage.py                SQLite persistence layer
  graph.py                  KnowledgeGraph high-level API
app.py                      Flask server (REST API + serves UI)
templates/
  index.html                Single-page web frontend
tests/
  test_storage.py           Storage layer tests
  test_graph.py             Graph API + persistence + search tests
  test_api.py               Flask endpoint tests
```

## Getting Started

### Requirements

- Python 3.10+
- Flask (`pip install flask`)
- pytest (for running tests)

### Run the server

```bash
python3 app.py
```

Open http://localhost:5000 in your browser.

### Run the tests

```bash
python3 -m pytest tests/ -v
```

## REST API

### Notes

| Method   | Endpoint                  | Description                          |
|----------|---------------------------|--------------------------------------|
| `GET`    | `/api/notes`              | List all notes                       |
| `POST`   | `/api/notes`              | Create a note                        |
| `GET`    | `/api/notes/<id>`         | Get a single note                    |
| `PUT`    | `/api/notes/<id>`         | Update a note                        |
| `DELETE` | `/api/notes/<id>`         | Delete a note and its links          |
| `GET`    | `/api/notes/search?q=...` | Search notes by title/content        |
| `GET`    | `/api/notes/tags/<tag>`   | Filter notes by tag                  |
| `GET`    | `/api/notes/<id>/related` | Get all notes linked to a given note |

### Links

| Method   | Endpoint                  | Description                    |
|----------|---------------------------|--------------------------------|
| `GET`    | `/api/notes/<id>/links`   | Get all links for a note       |
| `POST`   | `/api/links`              | Create a link between notes    |
| `PUT`    | `/api/links/<id>`         | Update a link's relationship   |
| `DELETE` | `/api/links/<id>`         | Delete a link                  |

### Example: Create a note

```bash
curl -X POST http://localhost:5000/api/notes \
  -H 'Content-Type: application/json' \
  -d '{"title": "Python Basics", "content": "Variables and loops", "tags": ["python"]}'
```

### Example: Link two notes

```bash
curl -X POST http://localhost:5000/api/links \
  -H 'Content-Type: application/json' \
  -d '{"source_id": "<id1>", "target_id": "<id2>", "relationship": "depends_on"}'
```

### Example: Search

```bash
curl 'http://localhost:5000/api/notes/search?q=python'
```

## Library Usage

The `knowledge_graph` package can be used directly in Python without the web server:

```python
from knowledge_graph import KnowledgeGraph, RelationshipType

graph = KnowledgeGraph(db_path="my_notes.db")

# Create notes
py = graph.create_note("Python", "A programming language", tags=["lang"])
js = graph.create_note("JavaScript", "Another language", tags=["lang"])

# Link them
graph.create_link(py.id, js.id, RelationshipType.RELATED_TO)

# Search
results = graph.search_notes("programming")

# Query relationships
links = graph.get_links_for_note(py.id)
related = graph.get_related_notes(py.id)

graph.close()
```
