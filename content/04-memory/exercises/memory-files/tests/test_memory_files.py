from collections.abc import Callable
from pathlib import Path

import pytest
from agent import run_agent
from conftest import Replay
from memory import MAX_CHARS, read_memory, safe_path, start_message, write_memory, memory_index
from textcheck import check_text
from tools import ToolError

ReplayFactory = Callable[..., Replay]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """An empty memory folder, inside a parent folder that holds a 'secret' file."""
    (tmp_path / "secret.md").write_text("# Not yours")
    folder = tmp_path / "memory"
    folder.mkdir()
    return folder


def rejected(root: Path, path: str) -> str:
    with pytest.raises(ToolError) as e:
        safe_path(root, path)
    return str(e.value)


# --- safe_path ------------------------------------------------------------------------------


def test_a_relative_path_becomes_a_file_inside_the_folder(root: Path) -> None:
    assert safe_path(root, "preferences.md") == root.resolve() / "preferences.md"
    assert safe_path(root, "projects/assistant.md") == root.resolve() / "projects/assistant.md"


def test_an_absolute_path_is_rejected(root: Path) -> None:
    check_text(
        rejected(root, "/etc/passwd.md"),
        "Use a path relative to your memory folder, not /etc/passwd.md.",
    )


def test_a_path_that_climbs_out_is_rejected(root: Path) -> None:
    check_text(rejected(root, "../secret.md"), "../secret.md is outside your memory folder.")
    check_text(
        rejected(root, "notes/../../secret.md"),
        "notes/../../secret.md is outside your memory folder.",
    )


def test_an_encoded_path_is_decoded_first(root: Path) -> None:
    check_text(
        rejected(root, "%2e%2e/secret.md"),
        "%2e%2e/secret.md is outside your memory folder.",
    )


def test_a_link_that_points_outside_is_rejected(root: Path) -> None:
    (root / "link.md").symlink_to(root.parent / "secret.md")
    check_text(rejected(root, "link.md"), "link.md is outside your memory folder.")


def test_only_markdown_files(root: Path) -> None:
    check_text(rejected(root, "notes.txt"), "Memory files end in .md: notes.txt.")


# --- read_memory and write_memory -----------------------------------------------------------


def test_write_creates_the_folders_and_says_what_it_saved(root: Path) -> None:
    check_text(
        write_memory(root, "projects/assistant.md", "# Research assistant"),
        "Saved projects/assistant.md (20 characters).",
    )
    assert (root / "projects" / "assistant.md").read_text() == "# Research assistant"
    assert read_memory(root, "projects/assistant.md") == "# Research assistant"


def test_a_too_long_memory_is_not_written(root: Path) -> None:
    with pytest.raises(ToolError) as e:
        write_memory(root, "long.md", "x" * (MAX_CHARS + 1))
    check_text(
        str(e.value),
        f"Too long: {MAX_CHARS + 1} characters, the limit is {MAX_CHARS}. "
        "Keep one topic per file, in short lines.",
    )
    assert not (root / "long.md").exists(), "nothing is written when the text is too long"


def test_reading_a_missing_file_says_what_to_do(root: Path) -> None:
    with pytest.raises(ToolError) as e:
        read_memory(root, "nothing.md")
    check_text(str(e.value), "No memory file nothing.md. Call list_memories to see what exists.")


def test_write_and_read_check_the_path_too(root: Path) -> None:
    with pytest.raises(ToolError):
        write_memory(root, "../secret.md", "# Overwritten")
    assert (root.parent / "secret.md").read_text() == "# Not yours", "use safe_path in write"
    with pytest.raises(ToolError):
        read_memory(root, "../secret.md")


# --- memory_index and start_message ---------------------------------------------------------


def test_the_index_lists_each_file_with_its_first_line(root: Path) -> None:
    (root / "projects").mkdir()
    (root / "projects" / "assistant.md").write_text("\n# Research assistant in Python\nv3 done.")
    (root / "preferences.md").write_text("Prefers short answers.\nMetric units.")
    check_text(
        memory_index(root),
        "Your memory (files saved in earlier sessions; read one with read_memory):\n"
        "- preferences.md: Prefers short answers.\n"
        "- projects/assistant.md: Research assistant in Python",
    )


def test_an_empty_folder_has_an_empty_index(root: Path) -> None:
    check_text(memory_index(root), "Your memory is empty.")
    check_text(memory_index(root / "not-yet"), "Your memory is empty.")


def test_only_md_files_count(root: Path) -> None:
    (root / "notes.txt").write_text("Not a memory file.")
    check_text(memory_index(root), "Your memory is empty.")  # no .md files yet
    (root / "empty.md").write_text("\n   \n")
    (root / "plan.md").write_text("## Plan\nStep 1.")
    check_text(
        memory_index(root),
        "Your memory (files saved in earlier sessions; read one with read_memory):\n"
        "- empty.md: \n"
        "- plan.md: ## Plan",
    )


def test_the_first_message_is_the_index_then_the_task(root: Path) -> None:
    (root / "preferences.md").write_text("# Prefers short answers")
    check_text(
        start_message(root, "What is prompt caching?"),
        "Your memory (files saved in earlier sessions; read one with read_memory):\n"
        "- preferences.md: Prefers short answers\n\nWhat is prompt caching?",
    )


# --- the agent ------------------------------------------------------------------------------


def test_the_agent_saves_a_memory_through_the_tool(replay: ReplayFactory, root: Path) -> None:
    r = replay("save", "done")
    run_agent(r.client, "claude-haiku-5-5", "Remember: I like short answers.", root)
    assert r.requests[0]["messages"][0]["content"].startswith("Your memory is empty.\n\n")
    assert (root / "preferences.md").read_text().startswith("# Prefers short answers")


def test_a_path_attack_from_the_model_becomes_an_error_result(
    replay: ReplayFactory, root: Path
) -> None:
    r = replay("escape", "done")
    run_agent(r.client, "claude-haiku-5-5", "Save something.", root)
    [result] = r.requests[1]["messages"][-1]["content"]
    assert result["is_error"] is True
    check_text(result["content"], "../escape.md is outside your memory folder.")
    assert not (root.parent / "escape.md").exists()
