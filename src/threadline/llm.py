"""Local LLM inference via llama-cpp-python (Qwen3-4B GGUF)."""
from __future__ import annotations
import os
from pathlib import Path

_llm = None
_llm_tried = False

_MODEL_PATH = os.environ.get(
    "THREADLINE_LLM_MODEL",
    str(Path.home() / ".cache" / "threadline" / "qwen3-4b-q4_k_m.gguf"),
)


def _load_llm():
    global _llm, _llm_tried
    if _llm_tried:
        return _llm
    _llm_tried = True
    try:
        from llama_cpp import Llama
        if not Path(_MODEL_PATH).exists():
            _llm = None
            return None
        _llm = Llama(
            model_path=_MODEL_PATH,
            n_ctx=4096,
            n_threads=4,
            n_gpu_layers=0,
            verbose=False,
        )
    except Exception:
        _llm = None
    return _llm


def llm_available() -> bool:
    return _load_llm() is not None


def _build_conversation_block(
    messages: list[dict],
    max_messages: int = 200,
    sender_filter: str | None = None,
) -> str:
    """Format messages into a text block for the LLM prompt."""
    filtered = messages
    if sender_filter:
        filtered = [m for m in messages if m.get("sender") == sender_filter]

    if len(filtered) > max_messages:
        step = max(1, len(filtered) // max_messages)
        filtered = filtered[::step][:max_messages]

    lines = []
    for m in filtered:
        ts = m.get("timestamp", "")
        sender = m.get("sender", "")
        body = m.get("body", "")
        lines.append(f"[{ts}] {sender}: {body}")
    return "\n".join(lines)


def summarize_messages(
    messages: list[dict],
    *,
    max_messages: int = 200,
    sender_filter: str | None = None,
) -> str:
    """Generate a tactical summary of messages."""
    llm = _load_llm()
    if llm is None:
        return "LLM not available. Ensure the GGUF model is downloaded."

    conversation = _build_conversation_block(
        messages, max_messages=max_messages, sender_filter=sender_filter,
    )

    prompt = (
        "You are an investigative analyst reviewing seized communications. "
        "Provide a concise tactical summary of the following conversation. "
        "Identify key participants, topics discussed, any planned activities, "
        "locations mentioned, and items of investigative interest.\n\n"
        f"CONVERSATION:\n{conversation}\n\n"
        "TACTICAL SUMMARY:"
    )

    response = llm(prompt, max_tokens=512, temperature=0.3, stop=["\n\n\n"])
    return response["choices"][0]["text"].strip()


def sender_briefing(messages: list[dict], sender: str) -> str:
    """Generate an intelligence briefing for a specific sender."""
    llm = _load_llm()
    if llm is None:
        return "LLM not available."

    sender_msgs = [m for m in messages if m.get("sender") == sender]
    if not sender_msgs:
        return f"No messages found from {sender}."

    conversation = _build_conversation_block(
        sender_msgs, max_messages=150,
    )

    prompt = (
        f"You are an investigative analyst. Generate a brief intelligence profile "
        f"for the individual '{sender}' based on their messages below. "
        f"Include: communication patterns, key contacts mentioned, topics of interest, "
        f"tone/demeanor, and any red flags.\n\n"
        f"MESSAGES FROM {sender}:\n{conversation}\n\n"
        f"INTELLIGENCE BRIEFING:"
    )

    response = llm(prompt, max_tokens=512, temperature=0.3, stop=["\n\n\n"])
    return response["choices"][0]["text"].strip()


def ask(
    messages: list[dict],
    question: str,
    *,
    context_messages: int = 100,
) -> str:
    """Answer an investigator's question using the message dataset as context."""
    llm = _load_llm()
    if llm is None:
        return "LLM not available."

    conversation = _build_conversation_block(
        messages, max_messages=context_messages,
    )

    prompt = (
        "You are an investigative analyst with access to seized communications. "
        "Answer the investigator's question based ONLY on the messages provided. "
        "If the answer cannot be determined from the messages, say so.\n\n"
        f"MESSAGES:\n{conversation}\n\n"
        f"INVESTIGATOR'S QUESTION: {question}\n\n"
        "ANSWER:"
    )

    response = llm(prompt, max_tokens=512, temperature=0.3, stop=["\n\n\n"])
    return response["choices"][0]["text"].strip()


def ask_with_context(
    question: str,
    context_messages: list[dict],
) -> str:
    """Answer a question using pre-selected context (e.g. from semantic search / RAG)."""
    llm = _load_llm()
    if llm is None:
        return "LLM not available."

    conversation = _build_conversation_block(context_messages, max_messages=200)

    prompt = (
        "You are an investigative analyst. Answer the question based ONLY on these messages. "
        "If the answer cannot be determined, say so.\n\n"
        f"MESSAGES:\n{conversation}\n\n"
        f"QUESTION: {question}\n\nANSWER:"
    )

    response = llm(prompt, max_tokens=512, temperature=0.3, stop=["\n\n\n"])
    return response["choices"][0]["text"].strip()
