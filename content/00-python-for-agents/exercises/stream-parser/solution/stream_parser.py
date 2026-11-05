"""Turn a raw Server-Sent Events stream from the Messages API into pieces of text."""

import json
from collections.abc import Iterable, Iterator
from typing import Any


def parse_sse(lines: Iterable[str]) -> Iterator[dict[str, Any]]:
    """Yield one parsed JSON object per `data:` line, lazily."""
    for line in lines:
        if line.startswith("data:"):
            yield json.loads(line.removeprefix("data:"))


def text_deltas(events: Iterable[dict[str, Any]]) -> Iterator[str]:
    """Yield the text pieces of a streamed response, lazily."""
    for event in events:
        match event["type"]:
            case "content_block_delta" if event["delta"]["type"] == "text_delta":
                yield event["delta"]["text"]
            case "message_stop":
                return
            case "error":
                error = event["error"]
                raise RuntimeError(f"{error['type']}: {error['message']}")
