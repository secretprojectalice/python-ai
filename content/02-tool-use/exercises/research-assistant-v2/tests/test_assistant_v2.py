import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import pytest
from assistant import ResearchAssistant
from citations import CITATION_RULE, check_citations
from conftest import Replay
from research import read_document, research_tools
from sources import CorpusSource
from textcheck import check_text
from tools import Ask, Decision, Deny, Notebook
from trim import make_trim_result

ReplayFactory = Callable[..., Replay]
CORPUS = CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus")))


def make(r: Replay, **kwargs: Any) -> tuple[ResearchAssistant, Notebook]:
    notebook = Notebook()
    tools = research_tools(CORPUS) + notebook.tools()
    return ResearchAssistant(r.client, model="claude-haiku-5-5", tools=tools, **kwargs), notebook


def tool_result(r: Replay, request: int) -> dict[str, Any]:
    """The first tool_result sent in model call number `request` (1-based)."""
    last = r.requests[request - 1]["messages"][-1]
    assert last["role"] == "user", "tool results go back in a user message"
    return last["content"][0]  # type: ignore[no-any-return]


# --- check_citations ------------------------------------------------------------------------


def test_citations_split_into_read_and_not_read() -> None:
    text = "Caching helps [prompt-caching]. So does planning [planning]."
    assert check_citations(text, {"prompt-caching"}) == (["prompt-caching"], ["planning"])


def test_each_id_once_in_order_of_first_appearance() -> None:
    text = "A [b-doc]. B [a-doc]. C [b-doc]. D [c-doc]."
    assert check_citations(text, {"a-doc", "b-doc"}) == (["b-doc", "a-doc"], ["c-doc"])


def test_urls_are_ids_too() -> None:
    text = "See [https://example.com/page]."
    assert check_citations(text, {"https://example.com/page"}) == (
        ["https://example.com/page"],
        [],
    )


def test_no_citations() -> None:
    assert check_citations("No brackets here.", {"prompt-caching"}) == ([], [])


# --- make_trim_result -----------------------------------------------------------------------


def test_trim_leaves_short_results_alone() -> None:
    trim = make_trim_result(10)
    assert trim("search", {}, "0123456789") is None, "10 characters fit into max_chars=10"


def test_trim_cuts_and_says_how_much() -> None:
    trim = make_trim_result(10)
    check_text(
        trim("search", {}, "0123456789abcdef") or "",
        "0123456789\n[trimmed: showing 10 of 16 characters]",
    )


# --- the assistant --------------------------------------------------------------------------


def test_the_system_prompt_asks_for_citations(replay: ReplayFactory) -> None:
    r = replay("done")
    assistant, _ = make(r)
    assistant.ask("Hi")
    assert CITATION_RULE in r.requests[0]["system"], "add CITATION_RULE to the default system"


def test_reply_lists_verified_and_unverified_sources(replay: ReplayFactory) -> None:
    r = replay("read_caching", "cite_two")
    assistant, _ = make(r)
    reply = assistant.ask("What is prompt caching?")
    assert reply.sources == ["prompt-caching"], "read with read_document, then cited"
    assert reply.unverified == ["cost-control"], "cited, but never read"


def test_a_failed_read_does_not_count(replay: ReplayFactory) -> None:
    r = replay("read_missing", "cite_missing")
    assistant, _ = make(r)
    reply = assistant.ask("Read no-such-doc")
    assert tool_result(r, 2).get("is_error") is True
    assert (reply.sources, reply.unverified) == ([], ["no-such-doc"])


def test_reads_count_for_the_whole_session(replay: ReplayFactory) -> None:
    r = replay("read_caching", "done", "cite_caching")
    assistant, _ = make(r)
    assistant.ask("Read the caching article.")
    reply = assistant.ask("What did it say?")
    assert reply.sources == ["prompt-caching"], "read in the first question, cited in the second"


def test_reads_of_a_failed_question_are_rolled_back(replay: ReplayFactory) -> None:
    r = replay("read_caching", "overloaded", "cite_caching")
    assistant, _ = make(r)
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask("Read the caching article.")
    reply = assistant.ask("What did it say?")
    assert reply.unverified == ["prompt-caching"], "that read was rolled back with the question"


def test_after_hooks_run_on_every_tool_result(replay: ReplayFactory) -> None:
    r = replay("read_caching", "done")
    assistant, _ = make(r, after=[make_trim_result(60)])
    assistant.ask("Read the caching article.")
    full = read_document(CORPUS, "prompt-caching")
    check_text(
        tool_result(r, 2)["content"],
        f"{full[:60]}\n[trimmed: showing 60 of {len(full)} characters]",
    )


def test_before_hooks_can_block_a_call(replay: ReplayFactory) -> None:
    def no_notes(tool_name: str, tool_input: dict[str, Any]) -> Decision:
        return Deny("notes are off") if tool_name == "save_note" else None

    r = replay("save", "done")
    assistant, notebook = make(r, before=[no_notes])
    assistant.ask("Save a note.")
    assert notebook.notes == {}, "a denied call must not run"
    result = tool_result(r, 2)
    assert result.get("is_error") is True
    check_text(result["content"], "Blocked: notes are off")


def ask_first(tool_name: str, tool_input: dict[str, Any]) -> Decision:
    return Ask(f"Run {tool_name}?") if tool_name == "save_note" else None


def test_the_approver_answers_a_hook_question(replay: ReplayFactory) -> None:
    r = replay("save", "done")
    questions: list[str] = []

    def yes(question: str) -> bool:
        questions.append(question)
        return True

    assistant, notebook = make(r, before=[ask_first], approve=yes)
    assistant.ask("Save a note.")
    assert questions == ["Run save_note?"]
    assert notebook.notes == {"Caching": "Reuses the prefix."}


def test_without_an_approver_questions_are_denied(replay: ReplayFactory) -> None:
    r = replay("save", "done")
    assistant, notebook = make(r, before=[ask_first])
    assistant.ask("Save a note.")
    assert notebook.notes == {}, "with no approver, nobody can say yes"
    check_text(tool_result(r, 2)["content"], "Blocked: the user did not approve. (Run save_note?)")
