"""Flask REST API for the Personal Knowledge Graph."""

from flask import Flask, jsonify, render_template, request

from knowledge_graph import KnowledgeGraph, RelationshipType

app = Flask(__name__)
graph = KnowledgeGraph(db_path="knowledge_graph.db")

VALID_RELATIONSHIPS = {r.value for r in RelationshipType}


def _note_to_dict(note):
    return {
        "id": note.id,
        "title": note.title,
        "content": note.content,
        "tags": note.tags,
        "metadata": note.metadata,
        "created_at": note.created_at.isoformat(),
        "updated_at": note.updated_at.isoformat(),
    }


def _link_to_dict(link):
    return {
        "id": link.id,
        "source_id": link.source_id,
        "target_id": link.target_id,
        "relationship": link.relationship.value,
        "created_at": link.created_at.isoformat(),
    }


# ── Pages ──────────────────────────────────────────────────────


@app.route("/")
def index():
    return render_template("index.html")


# ── Note endpoints ─────────────────────────────────────────────


@app.route("/api/notes", methods=["GET"])
def list_notes():
    notes = graph.list_notes()
    return jsonify([_note_to_dict(n) for n in notes])


@app.route("/api/notes", methods=["POST"])
def create_note():
    data = request.get_json(force=True)
    title = data.get("title", "").strip()
    content = data.get("content", "").strip()
    if not title or not content:
        return jsonify({"error": "title and content are required"}), 400
    tags = data.get("tags", [])
    metadata = data.get("metadata", {})
    note = graph.create_note(title, content, tags=tags, metadata=metadata)
    return jsonify(_note_to_dict(note)), 201


@app.route("/api/notes/<note_id>", methods=["GET"])
def get_note(note_id):
    try:
        note = graph.get_note(note_id)
    except KeyError:
        return jsonify({"error": "Note not found"}), 404
    return jsonify(_note_to_dict(note))


@app.route("/api/notes/<note_id>", methods=["PUT"])
def update_note(note_id):
    data = request.get_json(force=True)
    try:
        note = graph.update_note(
            note_id,
            title=data.get("title"),
            content=data.get("content"),
            tags=data.get("tags"),
            metadata=data.get("metadata"),
        )
    except KeyError:
        return jsonify({"error": "Note not found"}), 404
    return jsonify(_note_to_dict(note))


@app.route("/api/notes/<note_id>", methods=["DELETE"])
def delete_note(note_id):
    try:
        graph.delete_note(note_id)
    except KeyError:
        return jsonify({"error": "Note not found"}), 404
    return jsonify({"deleted": note_id})


@app.route("/api/notes/search", methods=["GET"])
def search_notes():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"error": "query parameter 'q' is required"}), 400
    notes = graph.search_notes(q)
    return jsonify([_note_to_dict(n) for n in notes])


@app.route("/api/notes/tags/<tag>", methods=["GET"])
def filter_by_tag(tag):
    notes = graph.find_notes_by_tag(tag)
    return jsonify([_note_to_dict(n) for n in notes])


@app.route("/api/notes/<note_id>/related", methods=["GET"])
def get_related_notes(note_id):
    try:
        related = graph.get_related_notes(note_id)
    except KeyError:
        return jsonify({"error": "Note not found"}), 404
    return jsonify([_note_to_dict(n) for n in related])


# ── Link endpoints ─────────────────────────────────────────────


@app.route("/api/notes/<note_id>/links", methods=["GET"])
def get_note_links(note_id):
    try:
        links = graph.get_links_for_note(note_id)
    except KeyError:
        return jsonify({"error": "Note not found"}), 404
    return jsonify([_link_to_dict(lk) for lk in links])


@app.route("/api/links", methods=["POST"])
def create_link():
    data = request.get_json(force=True)
    source_id = data.get("source_id", "").strip()
    target_id = data.get("target_id", "").strip()
    rel = data.get("relationship", "").strip()
    if not source_id or not target_id or not rel:
        return jsonify({"error": "source_id, target_id, and relationship are required"}), 400
    if rel not in VALID_RELATIONSHIPS:
        return jsonify({"error": f"relationship must be one of {sorted(VALID_RELATIONSHIPS)}"}), 400
    try:
        link = graph.create_link(source_id, target_id, RelationshipType(rel))
    except KeyError as e:
        return jsonify({"error": str(e)}), 404
    except ValueError as e:
        return jsonify({"error": str(e)}), 409
    return jsonify(_link_to_dict(link)), 201


@app.route("/api/links/<link_id>", methods=["PUT"])
def update_link(link_id):
    data = request.get_json(force=True)
    rel = data.get("relationship", "").strip()
    if rel not in VALID_RELATIONSHIPS:
        return jsonify({"error": f"relationship must be one of {sorted(VALID_RELATIONSHIPS)}"}), 400
    try:
        link = graph.update_link(link_id, RelationshipType(rel))
    except KeyError:
        return jsonify({"error": "Link not found"}), 404
    return jsonify(_link_to_dict(link))


@app.route("/api/links/<link_id>", methods=["DELETE"])
def delete_link(link_id):
    try:
        graph.delete_link(link_id)
    except KeyError:
        return jsonify({"error": "Link not found"}), 404
    return jsonify({"deleted": link_id})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
