"""Long-term memory as a folder of Markdown files, behind four tools."""

from pathlib import Path
from urllib.parse import unquote  # noqa: F401 (for safe_path)

from tools import Tool, ToolError

MAX_CHARS = 2000  # the longest a memory file may be
INDEX_HEADER = "Your memory (files saved in earlier sessions; read one with read_memory):"
EMPTY_INDEX = "Your memory is empty."


def safe_path(root: Path, path: str) -> Path:
    # TODO: the file inside root that path names, as an absolute Path. The path comes from
    # the model: decode it with unquote(path), then reject (raise ToolError, see the task)
    # an absolute path, a path that ends up outside root after resolving, and a path that
    # doesn't end in .md.
    raise NotImplementedError


def read_memory(root: Path, path: str) -> str:
    # TODO: the file's text. A missing file raises ToolError (see the task).
    raise NotImplementedError


def write_memory(root: Path, path: str, text: str) -> str:
    # TODO: write text to the file, creating its folders, and say what was saved. Text
    # longer than MAX_CHARS raises ToolError and writes nothing (see the task).
    raise NotImplementedError


def delete_memory(root: Path, path: str) -> str:
    """Given: delete one memory file."""
    file = safe_path(root, path)
    if not file.is_file():
        raise ToolError(f"No memory file {path}. Call list_memories to see what exists.")
    file.unlink()
    return f"Deleted {path}."


def memory_index(root: Path) -> str:
    # TODO: one line per memory file under root, sorted by path, under INDEX_HEADER:
    # "- <path>: <first non-empty line, without a leading '# '>". EMPTY_INDEX when there
    # are no files (see the task).
    raise NotImplementedError


def start_message(root: Path, task: str) -> str:
    # TODO: the session's first message: the memory index, a blank line, then the task.
    raise NotImplementedError


def memory_tools(root: Path) -> list[Tool]:
    """Given: the four memory tools over the folder root."""
    path_prop = {
        "type": "string",
        "description": "A path inside your memory folder, ending in .md, for example "
        "'preferences.md' or 'projects/assistant.md'.",
    }
    return [
        Tool(
            "list_memories",
            "List your memory files, each with its first line.",
            {"type": "object", "properties": {}, "required": []},
            lambda: memory_index(root),
            read_only=True,
        ),
        Tool(
            "read_memory",
            "Read one memory file in full.",
            {"type": "object", "properties": {"path": path_prop}, "required": ["path"]},
            lambda path: read_memory(root, path),
            read_only=True,
        ),
        Tool(
            "write_memory",
            f"Create or overwrite a memory file (at most {MAX_CHARS} characters). Start it "
            "with a one-line summary: that line is what you see in the index next session. "
            "Keep one topic per file and update a file instead of writing a second one.",
            {
                "type": "object",
                "properties": {"path": path_prop, "text": {"type": "string"}},
                "required": ["path", "text"],
            },
            lambda path, text: write_memory(root, path, text),
        ),
        Tool(
            "delete_memory",
            "Delete a memory file that is wrong or no longer useful.",
            {"type": "object", "properties": {"path": path_prop}, "required": ["path"]},
            lambda path: delete_memory(root, path),
        ),
    ]
