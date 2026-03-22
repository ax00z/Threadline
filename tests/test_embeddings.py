"""Semantic search / embeddings module tests."""

import pytest

try:
    from threadline.embeddings import (
        build_embeddings,
        search,
        find_similar,
        embeddings_available,
    )
    _HAS_DEPS = embeddings_available()
except ImportError:
    _HAS_DEPS = False

needs_embeddings = pytest.mark.skipif(
    not _HAS_DEPS, reason="sentence-transformers/usearch not installed",
)


@needs_embeddings
def test_build_embeddings_shape():
    msgs = [{"body": f"message number {i}", "sender": "A"} for i in range(10)]
    idx = build_embeddings(msgs)
    assert idx is not None
    assert len(idx.row_ids) == 10
    assert idx.dim > 0


@needs_embeddings
def test_build_embeddings_skips_empty():
    msgs = [{"body": "", "sender": "A"}, {"body": "   ", "sender": "B"}]
    idx = build_embeddings(msgs)
    assert idx is None


@needs_embeddings
def test_semantic_search_returns_results():
    msgs = [
        {"body": "lets meet at the park tomorrow", "sender": "A", "timestamp": "2025-01-01T10:00:00"},
        {"body": "send the money to my account", "sender": "B", "timestamp": "2025-01-01T11:00:00"},
        {"body": "the weather is nice today", "sender": "A", "timestamp": "2025-01-01T12:00:00"},
    ]
    idx = build_embeddings(msgs)
    results = search("meeting location", idx, msgs, k=2)
    assert len(results) > 0
    assert results[0]["score"] > 0
    assert "sender" in results[0]
    assert "body" in results[0]


@needs_embeddings
def test_find_similar():
    msgs = [
        {"body": "meet at the park at 5pm", "sender": "A", "timestamp": "2025-01-01T14:00:00"},
        {"body": "lets meet at the bridge at 6pm", "sender": "B", "timestamp": "2025-01-01T15:00:00"},
        {"body": "the stock market crashed today", "sender": "C", "timestamp": "2025-01-01T16:00:00"},
    ]
    idx = build_embeddings(msgs)
    results = find_similar(0, idx, msgs, k=2)
    assert len(results) > 0
    # should not include self
    assert all(r["row_id"] != 0 for r in results)


@needs_embeddings
def test_search_empty_query():
    msgs = [
        {"body": "hello world", "sender": "A", "timestamp": "2025-01-01T10:00:00"},
    ]
    idx = build_embeddings(msgs)
    results = search("", idx, msgs, k=5)
    # empty query still returns something (model encodes it)
    assert isinstance(results, list)


@needs_embeddings
def test_find_similar_out_of_range():
    msgs = [{"body": "hello", "sender": "A", "timestamp": "2025-01-01T10:00:00"}]
    idx = build_embeddings(msgs)
    results = find_similar(999, idx, msgs)
    assert results == []


def test_build_embeddings_no_deps():
    """Module gracefully returns None-ish when dependencies are missing."""
    # If deps are installed, this test just validates the import works.
    # If not installed, the needs_embeddings tests are skipped and this confirms
    # the module doesn't crash on import.
    try:
        from threadline.embeddings import embeddings_available as ea
        # Either True or False is fine, just shouldn't crash
        assert isinstance(ea(), bool)
    except ImportError:
        pass  # expected when deps not installed
