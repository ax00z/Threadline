"""API endpoint tests — upload, health, query, error handling."""

import io
import json
import pytest
from fastapi.testclient import TestClient
from threadline.api import app, _DENSE_GRAPH_EDGE_THRESHOLD, _build_graph


client = TestClient(app)


WA_SAMPLE = (
    "[1/15/25, 2:34 PM] Marcus: hey\n"
    "[1/15/25, 3:01 PM] Fiona: hi\n"
    "[1/15/25, 3:02 PM] Marcus: what's up\n"
)

TELEGRAM_SAMPLE = json.dumps({
    "name": "test",
    "type": "personal_chat",
    "messages": [
        {"id": 1, "type": "message", "date": "2025-01-10T10:00:00", "from": "Alpha", "text": "hey"},
        {"id": 2, "type": "message", "date": "2025-01-10T10:01:00", "from": "Bravo", "text": "yo"},
    ],
})

CSV_SAMPLE = "timestamp,sender,body\n2025-01-01T10:00:00,Petra,hello\n2025-01-01T10:01:00,Sven,hi\n"


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_upload_whatsapp():
    r = client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    assert r.status_code == 200
    data = r.json()
    assert data["stats"]["total_messages"] == 3
    assert data["stats"]["unique_senders"] == 2
    assert data["chain"]["valid"] is True
    assert data["chain"]["checked"] == 3


def test_upload_telegram():
    r = client.post("/api/upload", files={"file": ("export.json", TELEGRAM_SAMPLE, "application/json")})
    assert r.status_code == 200
    data = r.json()
    assert data["stats"]["total_messages"] == 2
    assert data["chain"]["valid"] is True


def test_upload_csv():
    r = client.post("/api/upload", files={"file": ("sms.csv", CSV_SAMPLE, "text/csv")})
    assert r.status_code == 200
    data = r.json()
    assert data["stats"]["total_messages"] == 2
    assert data["chain"]["valid"] is True


def test_upload_returns_graph():
    r = client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    data = r.json()
    assert "graph" in data
    assert len(data["graph"]["nodes"]) == 2
    assert len(data["graph"]["edges"]) >= 1


def test_build_graph_prunes_dense_networks():
    participants = [f"Person-{i:02d}" for i in range(30)]
    messages = []

    for cycle in range(12):
        for idx, sender in enumerate(participants):
            messages.append({
                "sender": sender,
                "timestamp": f"2025-01-01T00:{cycle:02d}:{idx:02d}",
                "body": f"msg {cycle}-{idx}",
            })

    graph = _build_graph(messages)

    assert len(graph["nodes"]) == len(participants)
    assert len(graph["edges"]) <= max(_DENSE_GRAPH_EDGE_THRESHOLD, len(participants) * 5)


def test_upload_returns_ner():
    chat = "[1/15/25, 2:34 PM] Marcus: call 555-867-5309\n"
    r = client.post("/api/upload", files={"file": ("chat.txt", chat, "text/plain")})
    data = r.json()
    assert data["ner"]["total_found"] >= 1


def test_upload_messages_have_chain_index():
    r = client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    data = r.json()
    for msg in data["messages"]:
        assert "chain_index" in msg


def test_upload_chain_valid():
    r = client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    chain = r.json()["chain"]
    assert chain["valid"] is True
    assert chain["checked"] > 0


def test_upload_rejects_unsupported_extension():
    r = client.post("/api/upload", files={"file": ("data.pdf", b"junk", "application/pdf")})
    assert r.status_code == 400


def test_upload_rejects_empty_file():
    r = client.post("/api/upload", files={"file": ("empty.txt", "", "text/plain")})
    assert r.status_code == 422


def test_query_after_upload():
    client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    r = client.post("/api/query", json={"sql": "SELECT COUNT(*) as cnt FROM messages"})
    assert r.status_code == 200
    data = r.json()
    assert data["row_count"] == 1
    assert data["rows"][0][0] == "3"


def test_query_select_only():
    client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    r = client.post("/api/query", json={"sql": "DROP TABLE messages"})
    assert r.status_code == 400


def test_query_delete_blocked():
    client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    r = client.post("/api/query", json={"sql": "DELETE FROM messages WHERE sender = 'Marcus'"})
    assert r.status_code == 400


def test_query_with_filter():
    client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    r = client.post("/api/query", json={"sql": "SELECT * FROM messages WHERE sender = 'Marcus'"})
    assert r.status_code == 200
    assert r.json()["row_count"] == 2


# ---------------------------------------------------------------------------
# NER label management (Phase 7A)
# ---------------------------------------------------------------------------
def test_get_ner_labels():
    r = client.get("/api/ner/labels")
    assert r.status_code == 200
    data = r.json()
    assert "default" in data
    assert "custom" in data
    assert isinstance(data["default"], list)
    assert isinstance(data["custom"], list)


def test_set_ner_labels():
    r = client.post("/api/ner/labels", json={"labels": ["code phrase", "safe house"]})
    assert r.status_code == 200
    data = r.json()
    assert "code phrase" in data["custom"]
    assert "safe house" in data["custom"]

    # Verify round-trip
    r2 = client.get("/api/ner/labels")
    assert "code phrase" in r2.json()["custom"]

    # Clean up
    client.post("/api/ner/labels", json={"labels": []})


def test_set_ner_labels_strips_whitespace():
    r = client.post("/api/ner/labels", json={"labels": ["  drug slang  ", "", "  "]})
    assert r.status_code == 200
    data = r.json()
    assert data["custom"] == ["drug slang"]

    # Clean up
    client.post("/api/ner/labels", json={"labels": []})


# ---------------------------------------------------------------------------
# Upload response includes AI availability flags
# ---------------------------------------------------------------------------
def test_upload_includes_ai_flags():
    r = client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    data = r.json()
    assert "semantic_available" in data
    assert "llm_available" in data
    assert isinstance(data["semantic_available"], bool)
    assert isinstance(data["llm_available"], bool)


def test_upload_ner_includes_gliner_flag():
    r = client.post("/api/upload", files={"file": ("chat.txt", WA_SAMPLE, "text/plain")})
    ner = r.json()["ner"]
    assert "gliner_active" in ner
    assert isinstance(ner["gliner_active"], bool)


# ---------------------------------------------------------------------------
# Semantic search endpoints (Phase 7B) — 503 when no embeddings are built
# ---------------------------------------------------------------------------
def test_semantic_search_without_upload():
    """Semantic search returns 503 when no embeddings are built."""
    import threadline.api as _api
    saved = _api._vector_index
    _api._vector_index = None
    try:
        r = client.post("/api/search/semantic", json={"query": "hello", "k": 5})
        assert r.status_code == 503
    finally:
        _api._vector_index = saved


def test_similar_search_without_upload():
    import threadline.api as _api
    saved = _api._vector_index
    _api._vector_index = None
    try:
        r = client.post("/api/search/similar", json={"row_id": 0, "k": 5})
        assert r.status_code == 503
    finally:
        _api._vector_index = saved
