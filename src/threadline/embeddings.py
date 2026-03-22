"""Semantic search via nomic-embed-text-v2 + usearch vector index.

Performance notes:
- Uses Matryoshka truncation (256-dim vs full 768) for ~3x faster indexing
- Deduplicates message bodies before encoding (chat data has many repeats)
- Batch size tuned for CPU throughput
"""
from __future__ import annotations

import os

# Suppress HuggingFace Hub warnings (symlinks, telemetry, auth)
# Must be set before sentence_transformers import triggers HF Hub
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from dataclasses import dataclass

_model = None
_model_tried = False

# Matryoshka dimension: nomic-embed-v2 supports truncation to 256/512/768.
# 256 is ~95% as accurate as 768 but 3x faster to index and search.
_EMBED_DIM = 256


def _load_model():
    global _model, _model_tried
    if _model_tried:
        return _model
    _model_tried = True
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(
            "nomic-ai/nomic-embed-text-v2-moe",
            trust_remote_code=True,
            truncate_dim=_EMBED_DIM,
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
    batch_size: int = 512,
) -> VectorIndex | None:
    """Compute embeddings for all messages and build a usearch vector index.

    Deduplicates bodies first (chat data often has repeated messages),
    encodes unique texts, then maps back to all row_ids.
    """
    model = _load_model()
    if model is None:
        return None

    import numpy as np
    from usearch.index import Index

    # Deduplicate: map unique body -> list of row_ids
    body_to_rows: dict[str, list[int]] = {}
    for i, msg in enumerate(messages):
        body = msg.get("body", "").strip()
        if body:
            body_to_rows.setdefault(body, []).append(i)

    if not body_to_rows:
        return None

    unique_bodies = list(body_to_rows.keys())
    prefixed = [f"search_document: {b}" for b in unique_bodies]

    vectors = model.encode(prefixed, batch_size=batch_size, show_progress_bar=False)
    dim = vectors.shape[1]

    # Expand back: each unique vector maps to all its row_ids
    all_row_ids: list[int] = []
    all_vectors: list = []
    for vec, body in zip(vectors, unique_bodies):
        for rid in body_to_rows[body]:
            all_row_ids.append(rid)
            all_vectors.append(vec)

    vecs_array = np.array(all_vectors)
    index = Index(ndim=dim, metric="cos")
    index.add(np.arange(len(all_row_ids)), vecs_array)

    return VectorIndex(index=index, row_ids=all_row_ids, dim=dim)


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
