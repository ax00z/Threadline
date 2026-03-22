from __future__ import annotations
import asyncio
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import networkx as nx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from threadline.anomaly import detect_anomalies
from threadline.crypto import build_chain, verify_chain
from threadline.ner import extract_from_messages, _DEFAULT_GLINER_LABELS
from threadline.pairwise import compute_pairwise
from threadline.parser import parse_file, detect_format
from threadline.sentiment import analyze_sentiment
from threadline.store import MessageStore
from threadline.heatmap import build_heatmap
from threadline.response_time import compute_response_times
from threadline.intel import analyze_intel

app = FastAPI(title="Threadline")
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000", "http://127.0.0.1:8001", "http://localhost:8001"],
    allow_methods=["*"],
    allow_headers=["*"],
)

import sys as _sys
if getattr(_sys, 'frozen', False):
    _WEB_BUILD = Path(_sys._MEIPASS) / "web" / "build"
else:
    _WEB_BUILD = Path(__file__).resolve().parent.parent.parent / "web" / "build"

_ACCEPTED = {".txt", ".json", ".csv"}
_REPLY_WINDOW_SECS = 3600  # 1 hour window for consecutive-message edges
_DENSE_GRAPH_NODE_THRESHOLD = 25
_DENSE_GRAPH_EDGE_THRESHOLD = 160
_MAX_NEIGHBORS_PER_NODE = 5

_store = MessageStore()

# ---------------------------------------------------------------------------
# Module-level state for AI features
# ---------------------------------------------------------------------------
_custom_ner_labels: list[str] = []
_vector_index = None          # usearch VectorIndex (Phase 7B)
_current_messages: list[dict] = []  # retained for search + LLM context


def _prune_dense_graph(G: nx.Graph) -> nx.Graph:
    edge_count = G.number_of_edges()
    node_count = G.number_of_nodes()
    if node_count < _DENSE_GRAPH_NODE_THRESHOLD or edge_count <= _DENSE_GRAPH_EDGE_THRESHOLD:
        return G

    pruned = nx.Graph()
    pruned.add_nodes_from(G.nodes(data=True))

    strongest_neighbors: dict[str, set[str]] = {}
    for node in G.nodes:
        ranked = sorted(
            G.edges(node, data=True),
            key=lambda item: (
                item[2].get("weight", 1),
                G.nodes[item[1]].get("message_count", 0),
                item[1],
            ),
            reverse=True,
        )
        strongest_neighbors[node] = {
            neighbor
            for _, neighbor, _ in ranked[:_MAX_NEIGHBORS_PER_NODE]
        }

    for u, v, data in sorted(
        G.edges(data=True),
        key=lambda item: (
            item[2].get("weight", 1),
            G.nodes[item[0]].get("message_count", 0) + G.nodes[item[1]].get("message_count", 0),
            item[0],
            item[1],
        ),
        reverse=True,
    ):
        if v in strongest_neighbors[u] or u in strongest_neighbors[v]:
            pruned.add_edge(u, v, **data)

    # Safety valve: if an unusually flat graph still remains very dense,
    # keep only the strongest global edges after the per-node pass.
    max_edges = max(_DENSE_GRAPH_EDGE_THRESHOLD, node_count * _MAX_NEIGHBORS_PER_NODE)
    if pruned.number_of_edges() > max_edges:
        trimmed = nx.Graph()
        trimmed.add_nodes_from(pruned.nodes(data=True))
        ranked_edges = sorted(
            pruned.edges(data=True),
            key=lambda item: (
                item[2].get("weight", 1),
                pruned.nodes[item[0]].get("message_count", 0) + pruned.nodes[item[1]].get("message_count", 0),
                item[0],
                item[1],
            ),
            reverse=True,
        )
        for u, v, data in ranked_edges[:max_edges]:
            trimmed.add_edge(u, v, **data)
        return trimmed

    return pruned


def _build_graph(messages: list[dict]) -> dict:
    G = nx.Graph()

    sender_counts: Counter[str] = Counter(m["sender"] for m in messages)
    for sender, count in sender_counts.items():
        G.add_node(sender, message_count=count)

    def _add_edge(a: str, b: str):
        if a == b:
            return
        if G.has_edge(a, b):
            G[a][b]["weight"] += 1
        else:
            G.add_edge(a, b, weight=1)

    # Build message_id → sender lookup for reply-based edges
    id_to_sender: dict = {}
    for m in messages:
        mid = m.get("message_id")
        if mid is not None:
            id_to_sender[mid] = m["sender"]

    # Pre-parse timestamps once
    parsed_ts: list[datetime | None] = []
    for m in messages:
        try:
            parsed_ts.append(datetime.fromisoformat(m["timestamp"]))
        except (ValueError, TypeError, KeyError):
            parsed_ts.append(None)

    for i, msg in enumerate(messages):
        # Reply-based edges (Telegram): direct connection between replier and replied-to
        reply_to = msg.get("reply_to")
        if reply_to is not None and reply_to in id_to_sender:
            _add_edge(msg["sender"], id_to_sender[reply_to])

        # Consecutive-message edges (all formats): within time window
        if i < len(messages) - 1:
            a = msg["sender"]
            b = messages[i + 1]["sender"]
            if a == b:
                continue
            ta, tb = parsed_ts[i], parsed_ts[i + 1]
            if ta is not None and tb is not None:
                if abs((tb - ta).total_seconds()) > _REPLY_WINDOW_SECS:
                    continue
            _add_edge(a, b)

    G = _prune_dense_graph(G)

    if len(G.nodes) == 0:
        return {"nodes": [], "edges": [], "communities": [], "sender_counts": {}}

    # TODO: these get slow on big graphs, might need to cache or run async
    degree_c = nx.degree_centrality(G)
    between_c = nx.betweenness_centrality(G, weight="weight")
    close_c = nx.closeness_centrality(G)
    pagerank = nx.pagerank(G, weight="weight")

    community_sets = nx.community.louvain_communities(G, weight="weight", seed=42)
    node_community: dict[str, int] = {}
    for idx, members in enumerate(community_sets):
        for member in members:
            node_community[member] = idx

    nodes = []
    for node, data in G.nodes(data=True):
        nodes.append({
            "id": node,
            "message_count": data["message_count"],
            "degree_centrality": round(degree_c[node], 4),
            "betweenness_centrality": round(between_c[node], 4),
            "closeness_centrality": round(close_c[node], 4),
            "pagerank": round(pagerank[node], 4),
            "community": node_community.get(node, 0),
        })

    edges = []
    for u, v, data in G.edges(data=True):
        edges.append({
            "source": u,
            "target": v,
            "weight": data["weight"],
        })

    nodes.sort(key=lambda n: n["message_count"], reverse=True)

    communities = []
    for idx, members in enumerate(community_sets):
        community_nodes = [n for n in nodes if n["community"] == idx]
        communities.append({
            "id": idx,
            "members": sorted(members),
            "size": len(members),
            "total_messages": sum(n["message_count"] for n in community_nodes),
        })
    communities.sort(key=lambda c: c["total_messages"], reverse=True)

    return {
        "nodes": nodes,
        "edges": edges,
        "communities": communities,
        "sender_counts": dict(sender_counts.most_common()),
    }


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------
@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    global _vector_index, _current_messages

    name = file.filename or ""
    ext = Path(name).suffix.lower()
    if ext not in _ACCEPTED:
        raise HTTPException(400, f"Unsupported file type '{ext}'. Send .txt, .json, or .csv")

    fmt = detect_format(name)
    with tempfile.NamedTemporaryFile(mode="wb", suffix=ext, delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        t0 = time.perf_counter()
        messages = [msg.to_dict() for msg in parse_file(tmp_path)]
        t1 = time.perf_counter()
        print(f"[perf] parse: {t1-t0:.2f}s ({len(messages)} msgs)")

        messages = build_chain(messages)
        t2 = time.perf_counter()
        print(f"[perf] chain: {t2-t1:.2f}s")

        if not messages:
            raise HTTPException(422, "No messages found in file")

        # Retain messages for search + LLM context
        _current_messages = messages

        # Try to import optional AI modules
        _build_embeddings_fn = None
        try:
            from threadline.embeddings import build_embeddings
            _build_embeddings_fn = build_embeddings
        except ImportError:
            pass

        # Run heavy analysis steps in parallel (all read-only on messages)
        results: dict = {}
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {
                pool.submit(_build_graph, messages): "graph",
                pool.submit(extract_from_messages, messages, custom_labels=_custom_ner_labels): "ner",
                pool.submit(analyze_sentiment, messages): "sentiment",
                pool.submit(compute_pairwise, messages): "pairwise",
                pool.submit(build_heatmap, messages): "heatmap",
                pool.submit(compute_response_times, messages): "response_times",
                pool.submit(analyze_intel, messages): "intel",
            }
            if _build_embeddings_fn is not None:
                futures[pool.submit(_build_embeddings_fn, messages)] = "embeddings"

            for future in as_completed(futures):
                name = futures[future]
                try:
                    results[name] = future.result()
                except Exception as exc:
                    print(f"[warn] {name} failed: {exc}")
                    results[name] = None
                print(f"[perf] {name}: {time.perf_counter()-t2:.2f}s")

        graph = results["graph"]
        ner = results["ner"]

        # Store vector index for semantic search
        _vector_index = results.get("embeddings")

        # Anomaly detection needs NER output, run after
        anomalies = detect_anomalies(messages, ner_entities=ner.get("entities"))
        t3 = time.perf_counter()
        print(f"[perf] anomalies: {t3-t2:.2f}s")

        _store.load(messages)

        stats = {
            "total_messages": len(messages),
            "unique_senders": len(graph["sender_counts"]),
            "senders": graph["sender_counts"],
            "first_message": messages[0]["timestamp"],
            "last_message": messages[-1]["timestamp"],
            "source_format": fmt,
        }

        chain = {"valid": True, "checked": len(messages), "broken_at": None}

        # Strip messages to only fields the frontend needs
        slim_messages = [
            {
                "timestamp": m["timestamp"],
                "sender": m["sender"],
                "body": m["body"],
                "line_number": m.get("line_number", 0),
                "chain_index": m.get("chain_index"),
                "source_format": m.get("source_format", ""),
            }
            for m in messages
        ]

        # Check AI feature availability
        _semantic_available = _vector_index is not None
        _llm_available = False
        try:
            from threadline.llm import llm_available
            _llm_available = llm_available()
        except ImportError:
            pass

        print(f"[perf] TOTAL: {time.perf_counter()-t0:.2f}s")

        return {
            "messages": slim_messages,
            "stats": stats,
            "graph": graph,
            "ner": ner,
            "chain": chain,
            "anomalies": anomalies,
            "pairwise": results["pairwise"],
            "sentiment": results["sentiment"],
            "heatmap": results["heatmap"],
            "response_times": results["response_times"],
            "intel": results["intel"],
            "semantic_available": _semantic_available,
            "llm_available": _llm_available,
        }
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# SQL Query
# ---------------------------------------------------------------------------
class QueryRequest(BaseModel):
    sql: str


@app.post("/api/query")
async def query(req: QueryRequest):
    result = _store.query(req.sql)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


# ---------------------------------------------------------------------------
# NER Label Management (Phase 7A)
# ---------------------------------------------------------------------------
class NerLabelsRequest(BaseModel):
    labels: list[str]


@app.get("/api/ner/labels")
def get_ner_labels():
    return {
        "default": _DEFAULT_GLINER_LABELS,
        "custom": _custom_ner_labels,
    }


@app.post("/api/ner/labels")
async def set_ner_labels(req: NerLabelsRequest):
    global _custom_ner_labels
    _custom_ner_labels = [l.strip() for l in req.labels if l.strip()]
    return {"custom": _custom_ner_labels}


# ---------------------------------------------------------------------------
# Semantic Search (Phase 7B)
# ---------------------------------------------------------------------------
class SemanticSearchRequest(BaseModel):
    query: str
    k: int = 20


@app.post("/api/search/semantic")
async def search_semantic(req: SemanticSearchRequest):
    if _vector_index is None:
        raise HTTPException(503, "Semantic search not available. Install AI dependencies: pip install -e '.[ai]'")
    try:
        from threadline.embeddings import search
        results = search(req.query, _vector_index, _current_messages, k=req.k)
        return {"results": results, "query": req.query}
    except ImportError:
        raise HTTPException(503, "Embeddings module not available")


class SimilarRequest(BaseModel):
    row_id: int
    k: int = 10


@app.post("/api/search/similar")
async def search_similar(req: SimilarRequest):
    if _vector_index is None:
        raise HTTPException(503, "Semantic search not available")
    try:
        from threadline.embeddings import find_similar
        results = find_similar(req.row_id, _vector_index, _current_messages, k=req.k)
        return {"results": results, "source_row_id": req.row_id}
    except ImportError:
        raise HTTPException(503, "Embeddings module not available")


# ---------------------------------------------------------------------------
# LLM: Summarize / Briefing / Ask (Phase 7C)
# ---------------------------------------------------------------------------
class SummarizeRequest(BaseModel):
    sender: str | None = None
    max_messages: int = 200


@app.post("/api/summarize")
async def summarize(req: SummarizeRequest):
    if not _current_messages:
        raise HTTPException(400, "No dataset loaded")
    try:
        from threadline.llm import summarize_messages, llm_available
    except ImportError:
        raise HTTPException(503, "LLM module not available. Install: pip install -e '.[ai]'")
    if not llm_available():
        raise HTTPException(503, "LLM model not found. Download the GGUF model file.")

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        lambda: summarize_messages(
            _current_messages,
            sender_filter=req.sender,
            max_messages=req.max_messages,
        ),
    )
    return {"summary": result, "sender": req.sender}


class SenderBriefingRequest(BaseModel):
    sender: str


@app.post("/api/briefing")
async def briefing(req: SenderBriefingRequest):
    if not _current_messages:
        raise HTTPException(400, "No dataset loaded")
    try:
        from threadline.llm import sender_briefing, llm_available
    except ImportError:
        raise HTTPException(503, "LLM module not available")
    if not llm_available():
        raise HTTPException(503, "LLM model not found")

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None, lambda: sender_briefing(_current_messages, req.sender),
    )
    return {"briefing": result, "sender": req.sender}


class AskRequest(BaseModel):
    question: str
    use_semantic: bool = True


@app.post("/api/ask")
async def ask_endpoint(req: AskRequest):
    if not _current_messages:
        raise HTTPException(400, "No dataset loaded")
    try:
        from threadline.llm import ask, ask_with_context, llm_available
    except ImportError:
        raise HTTPException(503, "LLM module not available")
    if not llm_available():
        raise HTTPException(503, "LLM model not found")

    loop = asyncio.get_event_loop()

    # RAG: use semantic search for context if available
    if req.use_semantic and _vector_index is not None:
        try:
            from threadline.embeddings import search as semantic_search
            search_results = semantic_search(
                req.question, _vector_index, _current_messages, k=30,
            )
            context = [
                {"timestamp": r["timestamp"], "sender": r["sender"], "body": r["body"]}
                for r in search_results
            ]
            result = await loop.run_in_executor(
                None, lambda: ask_with_context(req.question, context),
            )
        except ImportError:
            result = await loop.run_in_executor(
                None, lambda: ask(_current_messages, req.question),
            )
    else:
        result = await loop.run_in_executor(
            None, lambda: ask(_current_messages, req.question),
        )

    return {"answer": result, "question": req.question}


# ---------------------------------------------------------------------------
# SPA fallback
# ---------------------------------------------------------------------------
if _WEB_BUILD.is_dir():
    @app.get("/{path:path}")
    async def spa_fallback(path: str):
        file = _WEB_BUILD / path
        if file.is_file():
            return FileResponse(file)
        return FileResponse(_WEB_BUILD / "index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("threadline.api:app", host="127.0.0.1", port=8000, reload=True)
