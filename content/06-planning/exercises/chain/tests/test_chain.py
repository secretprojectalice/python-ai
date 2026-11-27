from collections.abc import Callable

from chain import (
    MAX_TOKENS,
    OUTLINE_PROMPT,
    WRITE_PROMPT,
    build_chain,
    outline_ok,
    write_message,
)
from conftest import Replay
from textcheck import check_text

ReplayFactory = Callable[..., Replay]
GOOD = "- What a prompt cache is\n- What breaks it\n- What it saves"
ARTICLE = "A prompt cache keeps the start of a prompt.\n\nA timestamp breaks it.\n\nIt cuts cost."


# --- outline_ok -----------------------------------------------------------------------------


def test_three_to_five_dash_lines_pass() -> None:
    assert outline_ok(GOOD)
    assert outline_ok("- a\n- b\n- c\n- d\n- e"), "5 lines is still within 3 to 5"


def test_too_few_or_too_many_lines_fail() -> None:
    assert not outline_ok("- a\n- b"), "2 lines: fewer than min_lines"
    assert not outline_ok("- a\n- b\n- c\n- d\n- e\n- f"), "6 lines: more than max_lines"


def test_a_line_without_a_dash_fails() -> None:
    assert not outline_ok("- a\nb\n- c"), "every line must start with '- '"
    assert not outline_ok("-a\n- b\n- c"), "'- ' is a dash and a space"


def test_blank_lines_and_surrounding_spaces_are_ignored() -> None:
    assert outline_ok("\n  - a\n\n- b  \n- c\n"), "count non-blank lines, each stripped"


def test_the_limits_are_parameters() -> None:
    assert not outline_ok(GOOD, min_lines=4), "3 lines with min_lines=4"
    assert outline_ok("- a", min_lines=1, max_lines=1)


# --- build_chain ----------------------------------------------------------------------------


def test_a_good_outline_goes_on_to_the_article(replay: ReplayFactory) -> None:
    r = replay("outline_good", "article")
    state = build_chain(r.client, "claude-haiku-5-5").invoke({"topic": "Prompt caching"})
    check_text(state["outline"], GOOD)
    check_text(state["article"], ARTICLE)
    assert "reason" not in state, "the reject node must not run after a good outline"


def test_each_step_sends_its_own_prompt(replay: ReplayFactory) -> None:
    r = replay("outline_good", "article")
    build_chain(r.client, "claude-sonnet-5-5").invoke({"topic": "Prompt caching"})
    first, second = r.requests
    assert first["system"] == OUTLINE_PROMPT and second["system"] == WRITE_PROMPT
    assert first["messages"] == [{"role": "user", "content": "Prompt caching"}]
    check_text(second["messages"][0]["content"], write_message("Prompt caching", GOOD))
    assert first["model"] == "claude-sonnet-5-5" and first["max_tokens"] == MAX_TOKENS


def test_a_bad_outline_is_rejected_without_a_second_call(replay: ReplayFactory) -> None:
    r = replay("outline_bad")  # a second call would fail: there is no response for it
    state = build_chain(r.client, "claude-haiku-5-5").invoke({"topic": "Prompt caching"})
    check_text(state["reason"], "The outline needs 3 to 5 lines starting with '- '.")
    assert "article" not in state
    assert len(r.requests) == 1, "the gate is code: no model call after a bad outline"


def test_the_gate_uses_the_limits_given_to_build_chain(replay: ReplayFactory) -> None:
    r = replay("outline_good")
    chain = build_chain(r.client, "claude-haiku-5-5", min_lines=4, max_lines=6)
    state = chain.invoke({"topic": "Prompt caching"})
    check_text(state["reason"], "The outline needs 4 to 6 lines starting with '- '.")


def test_the_graph_has_the_three_nodes_and_a_branch(replay: ReplayFactory) -> None:
    graph = build_chain(replay().client, "claude-haiku-5-5").get_graph()
    assert set(graph.nodes) == {"__start__", "outline", "write", "reject", "__end__"}
    edges = {(e.source, e.target, e.conditional) for e in graph.edges}
    assert edges == {
        ("__start__", "outline", False),
        ("outline", "write", True),
        ("outline", "reject", True),
        ("write", "__end__", False),
        ("reject", "__end__", False),
    }, "list the branch targets: add_conditional_edges('outline', gate, ['write', 'reject'])"
