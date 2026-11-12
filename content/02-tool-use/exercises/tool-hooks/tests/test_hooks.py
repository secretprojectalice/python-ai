from typing import Any

import pytest
from anthropic.types import ToolUseBlock
from hooks import make_approve_writes, redact_secrets, run_with_hooks
from textcheck import check_text
from toolkit import Ask, Decision, Deny, Modify, Tool, ToolError

CALLS: list[dict[str, Any]] = []  # every time a tool function really ran
LOG: list[str] = []  # the order hooks and the approver were called in


def search(query: str, limit: int = 5) -> str:
    CALLS.append({"tool": "search", "query": query, "limit": limit})
    return f"found {limit} for {query}"


def save(text: str) -> str:
    CALLS.append({"tool": "save", "text": text})
    return "saved"


def broken() -> str:
    raise ToolError("broken on purpose, key tvly-demo-456")


TOOLS = {
    "search": Tool("search", "Search.", {"type": "object"}, search, read_only=True),
    "save": Tool("save", "Save.", {"type": "object"}, save),
    "broken": Tool("broken", "Broken.", {"type": "object"}, broken, read_only=True),
}


@pytest.fixture(autouse=True)
def _reset() -> None:
    CALLS.clear()
    LOG.clear()


def block(name: str, **args: Any) -> ToolUseBlock:
    return ToolUseBlock(type="tool_use", id="t1", name=name, input=args)


def before_hook(name: str, decision: Decision = None) -> Any:
    def hook(tool_name: str, tool_input: dict[str, Any]) -> Decision:
        LOG.append(f"{name} saw {tool_input}")
        return decision

    return hook


def after_hook(name: str, suffix: str | None) -> Any:
    def hook(tool_name: str, tool_input: dict[str, Any], result: str) -> str | None:
        LOG.append(f"{name} saw {result!r}")
        return None if suffix is None else result + suffix

    return hook


def approver(answer: bool) -> Any:
    def approve(question: str) -> bool:
        LOG.append(f"asked {question!r}")
        return answer

    return approve


def run(
    b: ToolUseBlock,
    before: list[Any] | None = None,
    after: list[Any] | None = None,
    answer: bool = True,
) -> dict[str, Any]:
    return run_with_hooks(b, TOOLS, before or [], after or [], approver(answer))


# --- run_with_hooks: no hooks ---------------------------------------------------------------


def test_without_hooks_the_tool_just_runs() -> None:
    assert run(block("search", query="memory")) == {
        "type": "tool_result",
        "tool_use_id": "t1",
        "content": "found 5 for memory",
    }


def test_a_tool_error_is_an_error_result() -> None:
    result = run(block("broken"))
    assert result.get("is_error") is True
    check_text(result["content"], "broken on purpose, key tvly-demo-456")


# --- before-hooks ---------------------------------------------------------------------------


def test_before_hooks_run_in_order() -> None:
    run(block("search", query="a"), before=[before_hook("first"), before_hook("second")])
    assert LOG == ["first saw {'query': 'a'}", "second saw {'query': 'a'}"]


def test_deny_stops_everything() -> None:
    result = run(
        block("search", query="a"),
        before=[before_hook("first", Deny("searching is off today")), before_hook("second")],
        after=[after_hook("after", " (seen)")],
    )
    assert CALLS == [], "a denied tool must not run"
    assert LOG == ["first saw {'query': 'a'}"], "no hook runs after a Deny"
    assert result.get("is_error") is True
    check_text(result["content"], "Blocked: searching is off today")


def test_ask_and_approved_runs_the_tool() -> None:
    result = run(block("save", text="hi"), before=[before_hook("first", Ask("Save it?"))])
    assert LOG == ["first saw {'text': 'hi'}", "asked 'Save it?'"]
    assert CALLS == [{"tool": "save", "text": "hi"}]
    check_text(result["content"], "saved")


def test_ask_and_not_approved_blocks_the_tool() -> None:
    result = run(
        block("save", text="hi"),
        before=[before_hook("first", Ask("Save it?")), before_hook("second")],
        answer=False,
    )
    assert CALLS == [], "a tool the user didn't approve must not run"
    assert LOG == ["first saw {'text': 'hi'}", "asked 'Save it?'"], "no hook runs after a no"
    assert result.get("is_error") is True
    check_text(result["content"], "Blocked: the user did not approve. (Save it?)")


def test_modify_passes_the_new_input_on() -> None:
    result = run(
        block("search", query="a", limit=9),
        before=[before_hook("first", Modify({"query": "a", "limit": 2})), before_hook("second")],
        after=[after_hook("after", None)],
    )
    assert LOG[1] == "second saw {'query': 'a', 'limit': 2}", "the next hook sees the new input"
    assert CALLS == [{"tool": "search", "query": "a", "limit": 2}], "the tool gets it too"
    check_text(result["content"], "found 2 for a")


def test_modify_does_not_change_the_block() -> None:
    b = block("search", query="a", limit=9)
    run(b, before=[before_hook("first", Modify({"query": "a", "limit": 2}))])
    assert b.input == {"query": "a", "limit": 9}


# --- after-hooks ----------------------------------------------------------------------------


def test_after_hooks_run_in_order_and_each_sees_the_previous_result() -> None:
    result = run(
        block("search", query="a"),
        after=[after_hook("first", " +1"), after_hook("keeps", None), after_hook("last", " +2")],
    )
    assert LOG == [
        "first saw 'found 5 for a'",
        "keeps saw 'found 5 for a +1'",
        "last saw 'found 5 for a +1'",
    ]
    check_text(result["content"], "found 5 for a +1 +2")


def test_after_hooks_also_see_error_results() -> None:
    result = run(block("broken"), after=[after_hook("after", " (seen)")])
    assert result.get("is_error") is True, "an after-hook doesn't turn an error into a success"
    check_text(result["content"], "broken on purpose, key tvly-demo-456 (seen)")


def test_an_unknown_tool_is_an_error_result() -> None:
    result = run(block("nope"))
    assert result.get("is_error") is True
    check_text(result["content"], "Error: unknown tool 'nope'")


# --- make_approve_writes --------------------------------------------------------------------


def test_approve_writes_asks_before_a_write() -> None:
    decision = make_approve_writes(TOOLS)("save", {"text": "hi"})
    assert isinstance(decision, Ask), f"expected Ask(...), got {decision!r}"
    check_text(decision.question, 'Allow save with {"text": "hi"}?')


def test_approve_writes_lets_reads_through() -> None:
    assert make_approve_writes(TOOLS)("search", {"query": "a"}) is None


def test_approve_writes_leaves_unknown_tools_alone() -> None:
    assert make_approve_writes(TOOLS)("nope", {}) is None


# --- redact_secrets -------------------------------------------------------------------------


def test_redact_replaces_every_key() -> None:
    text = "keys: sk-ant-demo-123 and tvly-demo-456."
    check_text(redact_secrets("t", {}, text) or "", "keys: [REDACTED] and [REDACTED].")


def test_redact_returns_none_when_there_is_nothing_to_hide() -> None:
    assert redact_secrets("t", {}, "no secrets here") is None


def test_redact_as_an_after_hook() -> None:
    result = run(block("broken"), after=[redact_secrets])
    check_text(result["content"], "broken on purpose, key [REDACTED]")
