import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import pytest
from assistant import SYSTEM_PROMPT, ResearchAssistant
from citations import CITATION_RULE
from conftest import Replay
from memory import MEMORY_RULE
from research import research_tools
from sources import CorpusSource
from textcheck import check_text

ReplayFactory = Callable[..., Replay]
CORPUS = CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus")))
SUMMARY = "Q: what is prompt caching? Read [prompt-caching]: the API reuses an unchanged prefix."
QUEUED = "Queued: add preferences.md. It is saved when this answer is done."


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path / "memory"


def make(r: Replay, root: Path, **kwargs: Any) -> ResearchAssistant:
    return ResearchAssistant(
        r.client, model="claude-haiku-5-5", tools=research_tools(CORPUS), memory_root=root, **kwargs
    )


def last_result(r: Replay, request: int) -> dict[str, Any]:
    """The first tool_result sent in model call number `request` (1-based)."""
    return r.requests[request - 1]["messages"][-1]["content"][0]  # type: ignore[no-any-return]


# --- given: memory in the system prompt and the tools ---------------------------------------


def test_the_system_prompt_and_tools_include_memory(replay: ReplayFactory, root: Path) -> None:
    r = replay("done")
    make(r, root).ask("Hi")
    assert r.requests[0]["system"][0]["text"] == (
        SYSTEM_PROMPT + "\n\n" + CITATION_RULE + "\n\n" + MEMORY_RULE
    ), "copy in the given snippet: the system prompt gets MEMORY_RULE"
    names = {t["name"] for t in r.requests[0]["tools"]}
    assert {"list_memories", "read_memory", "write_memory", "delete_memory"} <= names


# --- 1. memory survives compaction ----------------------------------------------------------


def test_a_session_starts_with_the_memory_index(replay: ReplayFactory, root: Path) -> None:
    root.mkdir()
    (root / "preferences.md").write_text("# Prefers TypeScript examples")
    r = replay("done")
    make(r, root).ask("What is prompt caching?")
    check_text(
        r.requests[0]["messages"][0]["content"],
        "Your memory (files saved in earlier sessions; read one with read_memory):\n"
        "- preferences.md: Prefers TypeScript examples\n\nWhat is prompt caching?",
    )


def test_the_index_comes_back_after_a_compaction(replay: ReplayFactory, root: Path) -> None:
    # Question 1's context is 5,000 tokens, over compact_at (4,000).
    r = replay("long_answer", "summary", "done")
    assistant = make(r, root, compact_at=4000)
    assistant.ask("What is prompt caching?")
    assistant.ask("What breaks it?")
    [first] = r.requests[2]["messages"]
    check_text(
        first["content"],
        f"Your memory is empty.\n\nSummary of the session so far:\n{SUMMARY}\n\nWhat breaks it?",
    )


# --- 2. memory writes as a transaction ------------------------------------------------------


def test_a_write_is_queued_and_saved_when_the_answer_is_done(
    replay: ReplayFactory, root: Path
) -> None:
    r = replay("save_pref", "done")
    reply = make(r, root).ask("Remember: TypeScript examples.")
    check_text(last_result(r, 2)["content"], QUEUED)
    assert reply.memory_log == ["added preferences.md: Saved during the session."]
    check_text(
        (root / "preferences.md").read_text().rsplit("\nUpdated: ", 1)[0],
        "# Prefers TypeScript examples\n\nSource: user",
    )


def test_a_failed_question_saves_nothing(replay: ReplayFactory, root: Path) -> None:
    r = replay("save_pref", "overloaded", "done")
    assistant = make(r, root)
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask("Remember: TypeScript examples.")
    assert not (root / "preferences.md").exists(), "a failed question's writes never happen"
    reply = assistant.ask("Hi")
    assert reply.memory_log == [], "the failed question's queue is gone, not saved later"


def test_writing_an_existing_file_is_an_update(replay: ReplayFactory, root: Path) -> None:
    root.mkdir()
    (root / "preferences.md").write_text("# Prefers Python examples")
    r = replay("save_pref", "done")
    reply = make(r, root).ask("I've switched to TypeScript.")
    check_text(last_result(r, 2)["content"], QUEUED.replace("add ", "update "))
    assert reply.memory_log == ["updated preferences.md: Saved during the session."]


def test_a_delete_is_queued_too(replay: ReplayFactory, root: Path) -> None:
    root.mkdir()
    (root / "preferences.md").write_text("# Prefers Python examples")
    r = replay("delete_pref", "done")
    reply = make(r, root).ask("Forget my preferences.")
    check_text(
        last_result(r, 2)["content"],
        "Queued: delete preferences.md. It is saved when this answer is done.",
    )
    assert reply.memory_log == ["deleted preferences.md: Saved during the session."]
    assert not (root / "preferences.md").exists()


def test_a_bad_path_is_an_error_for_the_model_at_once(replay: ReplayFactory, root: Path) -> None:
    r = replay("save_outside", "done")
    reply = make(r, root).ask("Save something.")
    result = last_result(r, 2)
    assert result.get("is_error") is True, "check the path with safe_path before queueing"
    check_text(result["content"], "../outside.md is outside your memory folder.")
    assert reply.memory_log == []


def test_a_write_after_reading_a_document_needs_approval(replay: ReplayFactory, root: Path) -> None:
    asked: list[str] = []

    def no(question: str) -> bool:
        asked.append(question)
        return False

    r = replay("read_caching", "save_reading", "done")
    reply = make(r, root, approve=no).ask("Read about caching and save what you learn.")
    assert asked == [
        "add reading/caching.md with content from a tool result? Saved during the session."
    ], "a write after a non-memory tool result has source 'tool': the rules ask a human"
    assert reply.memory_log == ["skipped reading/caching.md: not approved"]
    assert not (root / "reading" / "caching.md").exists()


def test_each_question_starts_with_a_clean_slate(replay: ReplayFactory, root: Path) -> None:
    asked: list[str] = []

    def yes(question: str) -> bool:
        asked.append(question)
        return True

    r = replay("read_caching", "done", "save_pref", "done")
    assistant = make(r, root, approve=yes)
    assistant.ask("Read about caching.")
    reply = assistant.ask("Remember: TypeScript examples.")
    assert asked == [], "question 2 read nothing outside memory: its write has source 'user'"
    assert reply.memory_log == ["added preferences.md: Saved during the session."]
