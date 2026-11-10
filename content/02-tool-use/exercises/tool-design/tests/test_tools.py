import re

import pytest
from agent import Tool, ToolError
from library import PAPERS
from tools import TOOLS

NAMES = {"search_papers", "get_paper", "list_new_papers"}


def tool(name: str) -> Tool:
    found = [t for t in TOOLS if t.name == name]
    assert found, f"TOOLS has no tool named {name!r} (found {[t.name for t in TOOLS]})"
    return found[0]


# --- The specs: what the model sees ---------------------------------------------------------


def test_tools_have_the_new_names() -> None:
    assert {t.name for t in TOOLS} == NAMES


@pytest.mark.parametrize("name", sorted(NAMES))
def test_description_says_when_to_use_it(name: str) -> None:
    description = tool(name).description
    assert "Use this when" in description, "say when the model should call the tool"
    assert len(description.split()) >= 20, "a few clear sentences, not a label"


@pytest.mark.parametrize("name", sorted(NAMES))
def test_every_input_is_described(name: str) -> None:
    schema = tool(name).input_schema
    assert schema["type"] == "object"
    for prop, spec in schema["properties"].items():
        assert spec.get("description"), f"{name}: input {prop!r} has no description"


def test_input_names_and_required() -> None:
    assert set(tool("search_papers").input_schema["properties"]) == {"query", "limit"}
    assert tool("search_papers").input_schema["required"] == ["query"]
    assert tool("search_papers").input_schema["properties"]["limit"]["type"] == "integer"
    assert tool("get_paper").input_schema["required"] == ["paper_id"]
    assert tool("get_paper").input_schema["properties"]["paper_id"]["type"] == "string"
    assert tool("list_new_papers").input_schema["required"] == ["since"]


def test_get_paper_says_where_ids_come_from() -> None:
    assert "search_papers" in tool("get_paper").description


def test_since_shows_the_date_format_with_an_example() -> None:
    since = tool("list_new_papers").input_schema["properties"]["since"]["description"]
    assert "YYYY-MM-DD" in since
    assert re.search(r"\d{4}-\d{2}-\d{2}", since), "add an example date such as 2026-03-01"


# --- The results: what the model gets back --------------------------------------------------


def test_search_matches_every_word_in_title_or_summary() -> None:
    assert tool("search_papers").fn(query="Memory agents") == (
        "[generative-agents-2023] Generative Agents: Interactive Simulacra of Human Behavior (2023)\n"
        "[reflexion-2023] Reflexion: Language Agents with Verbal Reinforcement Learning (2023)"
    )


def test_search_sorts_newest_first_then_by_id_and_limits() -> None:
    lines = tool("search_papers").fn(query="the", limit=3).splitlines()
    assert lines == [
        "[generative-agents-2023] Generative Agents: Interactive Simulacra of Human Behavior (2023)",
        "[memgpt-2023] MemGPT: Towards LLMs as Operating Systems (2023)",
        "[reflexion-2023] Reflexion: Language Agents with Verbal Reinforcement Learning (2023)",
    ]
    assert len(tool("search_papers").fn(query="the").splitlines()) == 5  # default limit


def test_search_with_no_hits_guides_the_model() -> None:
    assert tool("search_papers").fn(query="quantum cats") == (
        "No papers match 'quantum cats'. Try fewer or more general words."
    )


@pytest.mark.parametrize("limit", [0, 11, 50])
def test_search_rejects_a_bad_limit(limit: int) -> None:
    with pytest.raises(ToolError) as e:
        tool("search_papers").fn(query="agents", limit=limit)
    assert str(e.value) == f"limit must be between 1 and 10; got {limit}."


def test_get_paper_is_readable() -> None:
    assert tool("get_paper").fn(paper_id="memgpt-2023") == (
        "[memgpt-2023] MemGPT: Towards LLMs as Operating Systems (2023)\n"
        "Authors: Packer et al.\n"
        "Added: 2026-08-04\n" + str(next(p for p in PAPERS if p["id"] == "memgpt-2023")["summary"])
    )


def test_get_paper_cuts_a_long_summary() -> None:
    summary = str(next(p for p in PAPERS if p["id"] == "react-2022")["summary"])
    assert len(summary) > 300
    last = tool("get_paper").fn(paper_id="react-2022").splitlines()[-1]
    assert last == summary[:300] + "... [truncated]"


@pytest.mark.parametrize("bad", ["2", "react", "ReAct-2022"])
def test_get_paper_unknown_id_says_what_to_do(bad: str) -> None:
    with pytest.raises(ToolError) as e:
        tool("get_paper").fn(paper_id=bad)
    assert str(e.value) == f"No paper with id '{bad}'. Use search_papers to find paper ids."


def test_list_new_papers() -> None:
    assert tool("list_new_papers").fn(since="2026-05-20") == (
        "[memgpt-2023] MemGPT: Towards LLMs as Operating Systems (2023), added 2026-08-04\n"
        "[voyager-2023] Voyager: An Open-Ended Embodied Agent with Large Language Models "
        "(2023), added 2026-08-04\n"
        "[generative-agents-2023] Generative Agents: Interactive Simulacra of Human Behavior "
        "(2023), added 2026-05-20\n"
        "[tree-of-thoughts-2023] Tree of Thoughts: Deliberate Problem Solving with Large "
        "Language Models (2023), added 2026-05-20"
    )
    assert tool("list_new_papers").fn(since="2026-09-01") == "No papers added since 2026-09-01."


@pytest.mark.parametrize("bad", ["March 2026", "2026/03/01", "2026-13-01", "yesterday"])
def test_list_new_papers_explains_the_date_format(bad: str) -> None:
    with pytest.raises(ToolError) as e:
        tool("list_new_papers").fn(since=bad)
    assert str(e.value) == (
        f"since must be a date in YYYY-MM-DD format, for example 2026-03-01; got '{bad}'."
    )
