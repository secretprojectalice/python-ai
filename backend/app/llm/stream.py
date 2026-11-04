"""Rebuilds a Messages API response (content + usage) from a proxied SSE stream."""

import contextlib
import json
from typing import Any

from app.llm.pricing import Usage


def usage_from(data: dict[str, Any]) -> Usage:
    return Usage(
        input_tokens=int(data.get("input_tokens") or 0),
        output_tokens=int(data.get("output_tokens") or 0),
        cache_read_tokens=int(data.get("cache_read_input_tokens") or 0),
        cache_write_tokens=int(data.get("cache_creation_input_tokens") or 0),
    )


class StreamAccumulator:
    """Feed raw SSE bytes; read `message` (response-shaped dict) and `usage` at the end."""

    def __init__(self) -> None:
        self._buffer = b""
        self._usage: dict[str, Any] = {}
        self.message: dict[str, Any] = {"content": []}

    def feed(self, chunk: bytes) -> None:
        self._buffer += chunk
        while b"\n\n" in self._buffer:
            raw, self._buffer = self._buffer.split(b"\n\n", 1)
            for line in raw.decode(errors="replace").splitlines():
                if line.startswith("data:"):
                    try:
                        self._handle(json.loads(line.removeprefix("data:").strip()))
                    except (json.JSONDecodeError, AttributeError, TypeError):
                        continue

    def _handle(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        if kind == "message_start":
            msg = event.get("message", {})
            self.message.update({k: msg.get(k) for k in ("id", "model", "role")})
            self._usage.update(msg.get("usage") or {})
        elif kind == "content_block_start":
            self.message["content"].append(dict(event.get("content_block", {})))
        elif kind == "content_block_delta":
            blocks = self.message["content"]
            index = event.get("index", len(blocks) - 1)
            if not 0 <= index < len(blocks):
                return
            block, delta = blocks[index], event.get("delta", {})
            match delta.get("type"):
                case "text_delta":
                    block["text"] = block.get("text", "") + delta.get("text", "")
                case "thinking_delta":
                    block["thinking"] = block.get("thinking", "") + delta.get("thinking", "")
                case "input_json_delta":
                    block["partial_json"] = block.get("partial_json", "") + delta.get(
                        "partial_json", ""
                    )
        elif kind == "message_delta":
            self.message["stop_reason"] = event.get("delta", {}).get("stop_reason")
            self._usage.update(event.get("usage") or {})  # output_tokens is cumulative

    @property
    def usage(self) -> Usage:
        return usage_from(self._usage)

    def result(self) -> dict[str, Any]:
        for block in self.message["content"]:
            if block.get("type") == "tool_use" and "partial_json" in block:
                with contextlib.suppress(json.JSONDecodeError):
                    block["input"] = json.loads(block.pop("partial_json") or "{}")
        return {**self.message, "usage": self._usage}
