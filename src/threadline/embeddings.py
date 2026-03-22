"""Semantic search via nomic-embed-text-v2 + usearch vector index."""
from __future__ import annotations

from dataclasses import dataclass

_model = None
_model_tried = False


def _load_model():
    global _model, _model_tried
    if _model_tried:
        return _model
    _model_tried = True
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(
            "nomic-ai/nomic-embed-text-v2-moe", trust_remote_code=True,
        )
    except Exception:
        _model = None
    return _model


def embeddings_available() -> bool:
    return _load_model() is not None


@dataclass
class VectorIndex:
    """Wraps a usearch index + row_id mapping."""
    index: object          # usearch.Index
    row_ids: list[int]
    dim: int


def build_embeddings(
    messages: list[dict],
    batch_size: int = 256,
) -> VectorIndex | None:
    """Compute embeddings for all messages and build a usearch vector index.

    Called in the ThreadPoolExecutor alongside other analysis tasks.
    Returns None if dependencies are unavailable or no embeddable content.
    """
    model = _load_model()
    if model is None:
        return None

    import numpy as np
    from usearch.index import Index

    bodies: list[str] = []
    row_ids: list[int] = []
    for i, msg in enumerate(messages):
        body = msg.get("body", "").strip()
        if body:
            bodies.append(f"search_document: {body}")
            row_ids.append(i)

    if not bodies:
        return None

    vectors = model.encode(bodies, batch_size=batch_size, show_progress_bar=False)
    dim = vectors.shape[1]

    index = Index(ndim=dim, metric="cos")
    index.add(np.arange(len(row_ids)), vectors)

    return VectorIndex(index=index, row_ids=row_ids, dim=dim)


def search(
    query: str,
    vector_index: VectorIndex,
    messages: list[dict],
    k: int = 20,
) -> list[dict]:
    """Semantic search: returns top-k messages sorted by similarity."""
    model = _load_model()
    if model is None or vector_index is None:
        return []

    q_vec = model.encode([f"search_query: {query}"], show_progress_bar=False)
    matches = vector_index.index.search(q_vec, k)

    results: list[dict] = []
    for idx, distance in zip(matches.keys, matches.distances):
        row_id = vector_index.row_ids[int(idx)]
        if row_id < len(messages):
            msg = messages[row_id]
            results.append({
                "row_id": row_id,
                "timestamp": msg.get("timestamp", ""),
                "sender": msg.get("sender", ""),
                "body": msg.get("body", ""),
                "score": round(1.0 - float(distance), 4),
            })
    return results


def find_similar(
    row_id: int,
    vector_index: VectorIndex,
    messages: list[dict],
    k: int = 10,
) -> list[dict]:
    """Find messages semantically similar to a given message."""
    if vector_index is None:
        return []
    if row_id >= len(messages):
        return []

    model = _load_model()
    if model is None:
        return []

    body = messages[row_id].get("body", "")
    if not body.strip():
        return []

    q_vec = model.encode([f"search_query: {body}"], show_progress_bar=False)
    matches = vector_index.index.search(q_vec, k + 1)

    results: list[dict] = []
    for idx, distance in zip(matches.keys, matches.distances):
        rid = vector_index.row_ids[int(idx)]
        if rid == row_id:
            continue
        if rid < len(messages):
            msg = messages[rid]
            results.append({
                "row_id": rid,
                "timestamp": msg.get("timestamp", ""),
                "sender": msg.get("sender", ""),
                "body": msg.get("body", ""),
                "score": round(1.0 - float(distance), 4),
            })
    return results[:k]
