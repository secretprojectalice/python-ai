"""Turn a raw Server-Sent Events stream from the Messages API into pieces of text."""

import json  # noqa: F401  (you'll need it)
from collections.abc import Iterable, Iterator
from typing import Any


def parse_sse(lines: Iterable[str]) -> Iterator[dict[str, Any]]:
    """Yield one parsed JSON object per `data:` line, lazily."""
    # TODO: for each line starting with "data:", parse the JSON after the prefix and
    #       yield it. Skip every other line ("event: ...", blank lines).
    raise NotImplementedError


def text_deltas(events: Iterable[dict[str, Any]]) -> Iterator[str]:
    """Yield the text pieces of a streamed response, lazily."""
    # TODO: yield delta["text"] from "content_block_delta" events whose delta type is
    #       "text_delta"; stop at "message_stop"; raise RuntimeError on "error" events
    #       (see the task for the message format).
    raise NotImplementedError
