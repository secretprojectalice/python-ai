---
id: m4-memory-files
lesson: m4-memory-files
title: Memory as files
timeout_s: 120
hints:
  - "safe_path: `decoded = unquote(path)`; `Path(decoded).is_absolute()` for the first check; `file = (root / decoded).resolve()` and `file.is_relative_to(root.resolve())` for the second; `file.suffix != \".md\"` for the third. Return `file`."
  - "write_memory: `safe_path` first, then the length check, then `file.parent.mkdir(parents=True, exist_ok=True)` and `file.write_text(text)`. read_memory: `safe_path`, then `file.is_file()`."
  - "memory_index: `root.rglob(\"*.md\")` finds the files (check `root.is_dir()` first); `file.relative_to(root).as_posix()` is the path to show; `next((l for l in text.splitlines() if l.strip()), \"\")` is the first non-empty line, and `.removeprefix(\"# \")` drops the heading mark."
---
Give an agent a long-term memory: a folder of short Markdown files that it reads and writes through four tools, and that is still there next session. The model chooses every path, so the tools must make sure no path leaves the folder.

Given: `tools.py` (`Tool`, `ToolError`, `call_tool`), `agent.py` (a loop that starts the session with `start_message` and offers the memory tools), and in `memory.py`: `MAX_CHARS`, `INDEX_HEADER`, `EMPTY_INDEX`, `delete_memory`, and `memory_tools(root)`, the four tool definitions. Every function gets `root`, the memory folder, as a `Path`. A `ToolError`'s message is sent to the model as an error result.

### Python you'll need: paths and text

With `root = Path("memory")` and the current folder `/workspace`:

| Call | Result | Used in |
|---|---|---|
| `unquote("%2e%2e/a.md")` | `"../a.md"` (from `urllib.parse`) | `safe_path` |
| `Path("/etc/x.md").is_absolute()` | `True` (`False` for `"notes/x.md"`) | `safe_path` |
| `(root / "a/../b.md").resolve()` | `Path("/workspace/memory/b.md")`: absolute, `..` and links followed | `safe_path` |
| `p.is_relative_to(q)` | `True` if `p` is inside `q`; both must be absolute, so compare with `root.resolve()` | `safe_path` |
| `p.suffix` | `".md"` for `.../b.md` (a `Path` has no `.endswith`) | `safe_path` |
| `p.is_file()`, `p.is_dir()` | `True` if it exists and is a file / a folder | `read_memory`, `memory_index` |
| `p.parent.mkdir(parents=True, exist_ok=True)` | creates the file's folders, no error if they exist | `write_memory` |
| `p.read_text()`, `p.write_text(text)` | the file's text / writes it | all |
| `root.rglob("*.md")` | every `.md` file under `root`, in subfolders too, in no fixed order | `memory_index` |
| `p.relative_to(root).as_posix()` | `"projects/assistant.md"` for `memory/projects/assistant.md` | `memory_index` |
| `next((l.strip() for l in text.splitlines() if l.strip()), "")` | the first non-empty line, stripped; `""` if there is none | `memory_index` |
| `"# Title".removeprefix("# ")` | `"Title"` (only one leading `"# "` is removed; `lstrip("# ")` would remove every `#` and space) | `memory_index` |

Edit **`memory.py`**:

1. **`safe_path(root, path) -> Path`**: the file inside `root` that `path` names, as an absolute path. Decode `path` first with `unquote(path)` (from `urllib.parse`), so `%2e%2e/` counts as `../`. Then check, in this order, and raise `ToolError` with exactly these messages, where `{path}` is the path **as given**:

   | Check | Message |
   |---|---|
   | The decoded path is absolute | `Use a path relative to your memory folder, not {path}.` |
   | `(root / decoded).resolve()` is not inside `root.resolve()` | `{path} is outside your memory folder.` |
   | The file name doesn't end in `.md` | `Memory files end in .md: {path}.` |

   Resolving follows `..` and links, so `notes/../../secret.md` and a link that points outside are both caught by the second check. For example, with `root = Path("memory")` in `/workspace`:

   ```
   safe_path(root, "projects/assistant.md")  ->  /workspace/memory/projects/assistant.md
   safe_path(root, "../secret.md")           ->  ToolError: ../secret.md is outside your memory folder.
   ```

2. **`read_memory(root, path) -> str`**: the file's text. If there is no file at that path (nothing there, or a folder): `ToolError("No memory file {path}. Call list_memories to see what exists.")`.

3. **`write_memory(root, path, text) -> str`**: write `text` to the file, creating missing folders, and return `Saved {path} ({n} characters).`, where `n` is `len(text)`. Text longer than `MAX_CHARS` writes nothing and raises:

   ```
   Too long: {n} characters, the limit is {MAX_CHARS}. Keep one topic per file, in short lines.
   ```

   Both functions use `safe_path` before touching the file.

4. **`memory_index(root) -> str`**: the index that starts every session. This is where the earlier functions pay off: the model will pick files from this list and pass their paths back to `read_memory`.
   - Find every file whose name ends in `.md` anywhere under `root`, subfolders included. Ignore other files.
   - If `root` doesn't exist yet, or it holds **no `.md` files**, return `EMPTY_INDEX` (without `INDEX_HEADER`).
   - Otherwise return the value of the constant `INDEX_HEADER`, then one line per `.md` file: `- {path}: {first line}`, joined with `\n` and no newline at the end.
     - `{path}` is the file's path relative to `root`, with `/` between folders: `projects/assistant.md`.
     - `{first line}` is the file's first line that isn't empty or only spaces, stripped, with one leading `# ` removed if it starts with exactly that (`## Plan` stays `## Plan`). A file with no such line shows an empty first line: `- empty.md: `.
     - Lines are sorted by `{path}`.

   For example, with `memory/preferences.md` (`Prefers short answers.` on its first line) and `memory/projects/assistant.md` (a blank line, then `# Research assistant in Python`):

   ```
   Your memory (files saved in earlier sessions; read one with read_memory):
   - preferences.md: Prefers short answers.
   - projects/assistant.md: Research assistant in Python
   ```

5. **`start_message(root, task) -> str`**: the session's first message: `memory_index(root)`, a blank line, then `task`.

**Run** it twice. The memory folder is `memory/` in your workspace, so it's still there on the next Run. The first session tells the agent about you; the second asks a question, and the answer should follow what it saved. Open the files in `memory/` to see what it wrote; edit one by hand and run again. To start over, set `START_OVER = True` in `main.py` for one Run. **Check** tests the functions on a temporary folder and replays a model that tries to write outside it.
