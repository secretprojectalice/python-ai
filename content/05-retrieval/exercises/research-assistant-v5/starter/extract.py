"""The extraction call: the model proposes memory changes. Given: you don't need to edit this."""

from pathlib import Path
from typing import Any, Literal

from anthropic import Anthropic
from pydantic import BaseModel

EXTRACT_PROMPT = (
    "You maintain a user's long-term memory: a folder of short Markdown files that an "
    "assistant reads at the start of every session. You get the current memory files and the "
    "transcript of the session that just ended. Return the changes as operations:\n"
    "- add: a new file for a lasting fact about the user, a preference, or a procedure that "
    "worked;\n"
    "- update: a file the session adds to or contradicts. Return the file's full new text; "
    "when the session contradicts the file, the newer statement wins;\n"
    "- delete: a file that is no longer true.\n"
    "For each operation, set source to 'user' if the user said it, or 'tool' if it comes from "
    "a tool result, such as a web page or a document. Store only what will still be useful in "
    "a later session. Never store secrets (API keys, passwords, tokens), one-off details of "
    "this session, or anything easy to look up again. Start every file with a one-line "
    "summary, and don't write 'Source:' or 'Updated:' lines: the code adds them. Return an "
    "empty list if nothing should change."
)


class MemoryOp(BaseModel):
    action: Literal["add", "update", "delete"]
    path: str  # relative to the memory folder, ending in .md
    text: str  # the file's full new text; empty for delete
    source: Literal["user", "tool"]  # who said it: the user, or a tool result
    reason: str  # one short sentence, for the log


class MemoryOps(BaseModel):
    ops: list[MemoryOp]


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "ops": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["add", "update", "delete"]},
                    "path": {"type": "string"},
                    "text": {"type": "string"},
                    "source": {"type": "string", "enum": ["user", "tool"]},
                    "reason": {"type": "string"},
                },
                "required": ["action", "path", "text", "source", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["ops"],
    "additionalProperties": False,
}


class ExtractionError(Exception):
    """The model's answer could not be used."""


def memory_dump(root: Path) -> str:
    """Every memory file in full, for the extraction call. "(none yet)" if there are none."""
    files = sorted(root.rglob("*.md")) if root.is_dir() else []
    if not files:
        return "(none yet)"
    return "\n\n".join(
        f"=== {f.relative_to(root).as_posix()}\n{f.read_text().strip()}" for f in files
    )


def extract_memories(client: Anthropic, model: str, transcript: str, root: Path) -> list[MemoryOp]:
    """One structured-output call (lesson 1.3): the current memory and the transcript in,
    the proposed operations out."""
    content = (
        f"Current memory files:\n\n{memory_dump(root)}\n\n"
        f"Transcript of the session:\n\n{transcript}"
    )
    response = client.messages.create(
        model=model,
        max_tokens=2000,
        system=EXTRACT_PROMPT,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": content}],
    )
    if response.stop_reason in ("max_tokens", "refusal"):
        raise ExtractionError(f"no usable output: stop_reason={response.stop_reason}")
    raw = "".join(block.text for block in response.content if block.type == "text")
    return MemoryOps.model_validate_json(raw).ops
