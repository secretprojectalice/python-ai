from collections.abc import Callable
from typing import Any

import anthropic
import pytest
from assistant import (
    SYSTEM_PROMPT,
    AgentError,
    BudgetExceededError,
    ResearchAssistant,
)
from conftest import Replay
from tools import Notebook

ReplayFactory = Callable[..., Replay]
Q1 = "What are the main kinds of agent memory? Save a note."
Q2 = "Which is the simplest?"
CALL_COST = (1200 * 0.10 + 150 * 0.50) / 1_000_000  # every fixture: 1,200 in, 150 out


def make(r: Replay, **kwargs: Any) -> tuple[ResearchAssistant, Notebook]:
    notebook = Notebook()
    assistant = ResearchAssistant(
        r.client, model="claude-haiku-5-5", tools=notebook.tools(), **kwargs
    )
    return assistant, notebook


def test_first_call_sends_system_tools_and_question(replay: ReplayFactory) -> None:
    r = replay("simplest")
    assistant, _ = make(r)
    reply = assistant.ask(Q2)
    sent = r.requests[0]
    assert sent["system"] == SYSTEM_PROMPT
    assert [t["name"] for t in sent["tools"]] == ["save_note", "list_notes"]
    assert set(sent["tools"][0]) == {"name", "description", "input_schema"}
    assert sent["messages"] == [{"role": "user", "content": Q2}]
    assert sent["model"] == "claude-haiku-5-5" and sent["max_tokens"] == 2000
    assert (reply.text, reply.turns) == ("Working memory: it is just the conversation history you already send.", 1)


def test_runs_the_tool_loop(replay: ReplayFactory) -> None:
    r = replay("save", "saved_answer")
    assistant, notebook = make(r)
    reply = assistant.ask(Q1)
    assert list(notebook.notes) == ["Agent memory types"], "the save_note tool must actually run"
    assert reply.turns == 2
    assert reply.text.startswith("Saved.")
    results = r.requests[1]["messages"][2]
    assert results["role"] == "user"
    assert results["content"][0]["tool_use_id"] == "toolu_01Save"
    assert results["content"][0]["content"].startswith("Saved note 'Agent memory types'")


def test_history_carries_over_between_questions(replay: ReplayFactory) -> None:
    r = replay("save", "saved_answer", "simplest")
    assistant, _ = make(r)
    assistant.ask(Q1)
    assistant.ask(Q2)
    roles = [m["role"] for m in r.requests[2]["messages"]]
    assert roles == ["user", "assistant", "user", "assistant", "user"], (
        "question 2 is sent after question 1's tool call, tool result and answer"
    )
    assert r.requests[2]["messages"][-1] == {"role": "user", "content": Q2}
    assert len(assistant.messages) == 6


def test_usage_and_cost_add_up(replay: ReplayFactory) -> None:
    r = replay("save", "saved_answer", "simplest")
    assistant, _ = make(r)
    assistant.ask(Q1)
    assistant.ask(Q2)
    assert (assistant.input_tokens, assistant.output_tokens) == (3600, 450)
    assert assistant.cost_usd == pytest.approx(3 * CALL_COST)


def test_unknown_tool_is_reported_to_the_model(replay: ReplayFactory) -> None:
    r = replay("bogus_tool", "simplest")
    assistant, _ = make(r)
    assistant.ask(Q2)
    [error] = r.requests[1]["messages"][2]["content"]
    assert error == {
        "type": "tool_result",
        "tool_use_id": "toolu_01Bogus",
        "content": "Error: unknown tool 'search_web'",
        "is_error": True,
    }


def test_budget_is_checked_before_each_call(replay: ReplayFactory) -> None:
    r = replay("save", "saved_answer", "simplest")
    assistant, _ = make(r, budget_usd=1.5 * CALL_COST)
    assistant.ask(Q1)  # call 1 (under budget), call 2 (still under before it): over afterwards
    with pytest.raises(BudgetExceededError):
        assistant.ask(Q2)
    assert len(r.requests) == 2, "no model call once the budget is spent"


def test_budget_stop_mid_question_rolls_back(replay: ReplayFactory) -> None:
    r = replay("simplest", "save", "saved_answer")
    assistant, _ = make(r, budget_usd=1.5 * CALL_COST)
    assistant.ask(Q2)
    history = list(assistant.messages)
    with pytest.raises(BudgetExceededError):
        assistant.ask(Q1)  # call 2 runs (under budget), call 3 would exceed it
    assert len(r.requests) == 2
    assert assistant.messages == history, "the failed question leaves the history as it was"
    assert assistant.input_tokens == 2400, "tokens already spent stay counted"


def test_turn_limit_rolls_back(replay: ReplayFactory) -> None:
    r = replay("save", "save")
    assistant, _ = make(r, max_turns=2)
    with pytest.raises(AgentError, match="2 turns"):
        assistant.ask(Q1)
    assert assistant.messages == []
    assert len(r.requests) == 2


def test_api_error_rolls_back(replay: ReplayFactory) -> None:
    r = replay("save", "overloaded")
    assistant, _ = make(r)
    with pytest.raises(anthropic.APIStatusError):
        assistant.ask(Q1)
    assert assistant.messages == [], "no dangling tool_use after a failed question"
