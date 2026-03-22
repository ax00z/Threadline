"""LLM module tests — summarize, briefing, ask."""

import pytest

try:
    from threadline.llm import (
        summarize_messages,
        sender_briefing,
        ask,
        ask_with_context,
        llm_available,
    )
    _HAS_LLM = llm_available()
except ImportError:
    _HAS_LLM = False

needs_llm = pytest.mark.skipif(not _HAS_LLM, reason="LLM model not available")

SAMPLE_MSGS = [
    {"body": "meet at the warehouse at 9pm", "sender": "Marcus", "timestamp": "2025-01-01T21:00:00"},
    {"body": "bring the package", "sender": "Fiona", "timestamp": "2025-01-01T21:01:00"},
    {"body": "I'll be there with the van", "sender": "Marcus", "timestamp": "2025-01-01T21:02:00"},
    {"body": "make sure nobody follows you", "sender": "Fiona", "timestamp": "2025-01-01T21:03:00"},
]


@needs_llm
def test_summarize_basic():
    result = summarize_messages(SAMPLE_MSGS)
    assert isinstance(result, str)
    assert len(result) > 20


@needs_llm
def test_summarize_sender_filter():
    result = summarize_messages(SAMPLE_MSGS, sender_filter="Marcus")
    assert isinstance(result, str)
    assert len(result) > 10


@needs_llm
def test_sender_briefing():
    result = sender_briefing(SAMPLE_MSGS, "Marcus")
    assert isinstance(result, str)
    assert len(result) > 20


@needs_llm
def test_sender_briefing_unknown():
    result = sender_briefing(SAMPLE_MSGS, "Nobody")
    assert "No messages found" in result


@needs_llm
def test_ask_basic():
    result = ask(SAMPLE_MSGS, "Where is the meeting?")
    assert isinstance(result, str)
    assert len(result) > 5


@needs_llm
def test_ask_with_context():
    context = [
        {"body": "meet at Central Park at 3pm", "sender": "A", "timestamp": "2025-01-01T14:00:00"},
    ]
    result = ask_with_context("Where is the meeting?", context)
    assert isinstance(result, str)
    assert len(result) > 5


def test_summarize_no_llm():
    """When LLM is unavailable, returns an informative message."""
    try:
        from threadline.llm import summarize_messages as sm
        result = sm([])
        # Either a real summary or "not available" message
        assert isinstance(result, str)
    except ImportError:
        pass


def test_llm_module_import():
    """Module doesn't crash on import regardless of model availability."""
    try:
        from threadline.llm import llm_available as la
        assert isinstance(la(), bool)
    except ImportError:
        pass  # expected when llama-cpp-python not installed
