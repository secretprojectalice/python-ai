"""The end of a session: extract memories and apply them through the rules (lesson 4.2).
Given: you don't need to edit this file."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from anthropic import Anthropic

from extract import extract_memories
from rules import Approver, apply_ops

TOOL_RESULT_CHARS = 500  # tool results are cut in the transcript: the facts are in the answers


def transcript(messages: list[dict[str, Any]]) -> str:
    """The session as plain text, one line per block.

    User: What breaks the cache?
    Assistant called read_document({"doc_id": "prompt-caching"})
    Tool result: # Prompt caching (page 1 of 3) ...
    Assistant: A changing timestamp in the system prompt [prompt-caching].
    """
    lines = []
    for message in messages:
        content = message["content"]
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        for block in blocks:
            if block["type"] == "text":
                who = "User" if message["role"] == "user" else "Assistant"
                lines.append(f"{who}: {block['text']}")
            elif block["type"] == "tool_use":
                lines.append(f"Assistant called {block['name']}({json.dumps(block['input'])})")
            elif block["type"] == "tool_result":
                lines.append(f"Tool result: {str(block['content'])[:TOOL_RESULT_CHARS]}")
    return "\n".join(lines)


def end_session(
    client: Anthropic,
    model: str,
    messages: list[dict[str, Any]],
    root: Path,
    approve: Approver,
    today: date | None = None,
) -> list[str]:
    """One extraction call over the session, applied through apply_ops; returns its log."""
    if not messages:
        return []
    ops = extract_memories(client, model, transcript(messages), root)
    return apply_ops(root, ops, today or date.today(), approve)
