import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from agent import AgentError, Tool, run_agent
from conftest import FIXTURES, Replay

ReplayFactory = Callable[..., Replay]
TASK = "What is the combined population of Ukraine and Poland, in millions?"
POPULATION = {"Ukraine": 37.0, "Poland": 36.6}


def fixture_content(name: str) -> list[dict[str, Any]]:
    return json.loads(Path(FIXTURES, f"{name}.json").read_text())["content"]  # type: ignore[no-any-return]


class Tools:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get_population(self, country: str) -> float:
        self.calls.append(("get_population", {"country": country}))
        if country not in POPULATION:
            raise KeyError(f"no data for {country!r}")
        return POPULATION[country]

    def calculate(self, expression: str) -> float:
        self.calls.append(("calculate", {"expression": expression}))
        return 73.6

    def all(self) -> list[Tool]:
        schema = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}
        return [
            Tool("get_population", "Population in millions.", schema, self.get_population),
            Tool("calculate", "Arithmetic.", schema, self.calculate),
        ]


def run(r: Replay, tools: Tools, **kwargs: Any) -> Any:
    return run_agent(r.client, TASK, tools.all(), model="claude-haiku-5-5", **kwargs)


def test_sends_the_task_and_the_tool_definitions(replay: ReplayFactory) -> None:
    r, tools = replay("answer"), Tools()
    run(r, tools)
    sent = r.requests[0]
    assert sent["messages"] == [{"role": "user", "content": TASK}]
    assert [t["name"] for t in sent["tools"]] == ["get_population", "calculate"]
    assert set(sent["tools"][0]) == {"name", "description", "input_schema"}, (
        "send name, description and input_schema only (not the Python function)"
    )
    assert sent["max_tokens"] == 2000


def test_answers_directly_when_no_tool_is_needed(replay: ReplayFactory) -> None:
    result = run(replay("answer"), Tools())
    assert result.text == "Ukraine and Poland have about 73.6 million people combined."
    assert (result.stop_reason, result.turns) == ("end_turn", 1)


def test_runs_tools_until_the_final_answer(replay: ReplayFactory) -> None:
    r, tools = replay("lookups", "calculate", "answer"), Tools()
    result = run(r, tools)
    assert tools.calls == [
        ("get_population", {"country": "Ukraine"}),
        ("get_population", {"country": "Poland"}),
        ("calculate", {"expression": "37.0 + 36.6"}),
    ]
    assert result.text == "Ukraine and Poland have about 73.6 million people combined."
    assert (result.stop_reason, result.turns) == ("end_turn", 3)


def test_sends_the_assistant_turn_unchanged_then_all_results(replay: ReplayFactory) -> None:
    r = replay("lookups", "calculate", "answer")
    run(r, Tools())
    task, assistant, results = r.requests[1]["messages"]
    assert task == {"role": "user", "content": TASK}
    assert assistant == {"role": "assistant", "content": fixture_content("lookups")}, (
        "append response.content as it is: thinking, text and tool_use blocks"
    )
    assert results == {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "toolu_01Ukraine", "content": "37.0"},
            {"type": "tool_result", "tool_use_id": "toolu_01Poland", "content": "36.6"},
        ],
    }, "one user message with a tool_result per tool_use, in order, content as str"
    assert len(r.requests[2]["messages"]) == 5


def test_unknown_tool_becomes_an_error_result(replay: ReplayFactory) -> None:
    r = replay("unknown_tool", "answer")
    result = run(r, Tools())
    assert r.requests[1]["messages"][2]["content"] == [
        {
            "type": "tool_result",
            "tool_use_id": "toolu_01Gdp",
            "content": "Error: unknown tool 'get_gdp'",
            "is_error": True,
        }
    ]
    assert result.turns == 2


def test_tool_exception_becomes_an_error_result(replay: ReplayFactory) -> None:
    r = replay("atlantis", "answer")
    run(r, Tools())
    [error] = r.requests[1]["messages"][2]["content"]
    assert error["tool_use_id"] == "toolu_01Atlantis"
    assert error["is_error"] is True
    assert error["content"].startswith("Error: KeyError: ")
    assert "Atlantis" in error["content"]


def test_stops_after_max_turns(replay: ReplayFactory) -> None:
    r = replay("again", "again", "again")
    with pytest.raises(AgentError, match="3 turns"):
        run(r, Tools(), max_turns=3)
    assert len(r.requests) == 3, "exactly max_turns model calls, then stop"
