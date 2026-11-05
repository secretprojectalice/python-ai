from collections.abc import Iterator

import pytest
from stream_parser import parse_sse, text_deltas


def delta(text: str, kind: str = "text_delta") -> dict:  # type: ignore[type-arg]
    key = "text" if kind == "text_delta" else "partial_json"
    return {"type": "content_block_delta", "index": 0, "delta": {"type": kind, key: text}}


STREAM = [
    "event: message_start\n",
    'data: {"type":"message_start","message":{"id":"m1","content":[]}}\n',
    "\n",
    "event: content_block_delta\n",
    'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hel"}}\n',
    "\n",
    "event: ping\n",
    'data: {"type": "ping"}\n',
    "\n",
    "event: content_block_delta\n",
    'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"lo!"}}\n',
    "\n",
    "event: message_stop\n",
    'data: {"type":"message_stop"}\n',
    "\n",
]


def test_parse_sse_yields_data_lines_as_dicts() -> None:
    events = list(parse_sse(STREAM))
    assert [e["type"] for e in events] == [
        "message_start",
        "content_block_delta",
        "ping",
        "content_block_delta",
        "message_stop",
    ]
    assert events[1]["delta"]["text"] == "Hel"


def test_parse_sse_is_lazy() -> None:
    def network() -> Iterator[str]:
        yield STREAM[0]
        yield STREAM[1]
        raise AssertionError("parse_sse read past the first event: it must yield as it goes")

    assert next(parse_sse(network()))["type"] == "message_start"


def test_text_deltas_yields_only_text() -> None:
    events = [
        {"type": "message_start", "message": {}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        delta("Hel"),
        {"type": "ping"},
        delta('{"query": "mcp"}', kind="input_json_delta"),
        delta("lo!"),
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 3}},
        {"type": "message_stop"},
    ]
    assert list(text_deltas(events)) == ["Hel", "lo!"]


def test_text_deltas_stops_at_message_stop() -> None:
    events = [delta("done"), {"type": "message_stop"}, delta("ignored")]
    assert list(text_deltas(events)) == ["done"]


def test_text_deltas_is_lazy() -> None:
    def events() -> Iterator[dict]:  # type: ignore[type-arg]
        yield delta("first")
        raise AssertionError("text_deltas read past the first piece: it must yield as it goes")

    assert next(text_deltas(events())) == "first"


def test_error_event_raises() -> None:
    events = [
        delta("Hel"),
        {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}},
    ]
    pieces = text_deltas(events)
    assert next(pieces) == "Hel"
    with pytest.raises(RuntimeError, match="^overloaded_error: Overloaded$"):
        next(pieces)


def test_pipeline_end_to_end() -> None:
    assert "".join(text_deltas(parse_sse(STREAM))) == "Hello!"
