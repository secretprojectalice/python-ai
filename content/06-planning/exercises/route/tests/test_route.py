from collections.abc import Callable

from chunks import Chunk
from conftest import Replay
from langgraph.types import Send
from route import FAST_MODEL, STRONG_MODEL, answer_message, build_graph, fan_out, route
from textcheck import check_text

ReplayFactory = Callable[..., Replay]
CHUNKS = [
    Chunk("caching#0", "caching", "Caching", "Intro", "Caching > Intro\n\nA prefix is reused."),
    Chunk("compaction#0", "compaction", "Compaction", "Intro", "Compaction > Intro\n\nOld turns."),
    Chunk("caching#1", "caching", "Caching", "Pitfalls", "Caching > Pitfalls\n\nA timestamp."),
]
EASY = "What is prompt caching?"
HARD = "Compare prompt caching and compaction."


def ids(found: list[str]) -> list[str]:
    return [note.split("]")[0].lstrip("[") for note in found]


# --- route and fan_out ----------------------------------------------------------------------


def test_an_easy_question_goes_to_answer_fast() -> None:
    assert route({"question": EASY, "level": "easy"}) == "answer_fast"


def test_anything_else_goes_to_split() -> None:
    assert route({"question": HARD, "level": "hard"}) == "split"
    assert route({"question": HARD, "level": "unsure"}) == "split", (
        "when unsure, take the safe path"
    )


def test_fan_out_sends_one_branch_per_part() -> None:
    sends = fan_out({"question": HARD, "parts": ["caching", "compaction"]})
    assert all(isinstance(s, Send) for s in sends), "return Send objects"
    assert [(s.node, s.arg) for s in sends] == [
        ("search", {"part": "caching"}),
        ("search", {"part": "compaction"}),
    ], "each Send goes to 'search' with {'part': <one sub-question>}"


def test_without_parts_the_whole_question_is_searched() -> None:
    sends = fan_out({"question": HARD, "parts": []})
    assert [(s.node, s.arg) for s in sends] == [("search", {"part": HARD})], (
        "an empty Send list would run nothing and end the graph without an answer"
    )


# --- the graph ------------------------------------------------------------------------------


def test_the_easy_path_makes_two_cheap_calls(replay: ReplayFactory) -> None:
    r = replay("easy", "answer_fast")
    state = build_graph(r.client, CHUNKS).invoke({"question": EASY})
    check_text(state["answer"], "Prompt caching reuses an unchanged prompt prefix.")
    assert state["model"] == FAST_MODEL
    assert [req["model"] for req in r.requests] == [FAST_MODEL, FAST_MODEL]
    assert r.requests[1]["messages"][0]["content"] == EASY, "no notes on the easy path"


def test_the_hard_path_searches_every_part_and_answers_with_the_strong_model(
    replay: ReplayFactory,
) -> None:
    r = replay("hard", "split_three", "answer_strong")
    state = build_graph(r.client, CHUNKS).invoke({"question": HARD})
    assert sorted(set(ids(state["found"]))) == ["caching#0", "caching#1", "compaction#0"], (
        "found must keep the notes of every search branch: give it the operator.add reducer"
    )
    assert state["model"] == STRONG_MODEL
    assert [req["model"] for req in r.requests] == [FAST_MODEL, FAST_MODEL, STRONG_MODEL]
    check_text(r.requests[2]["messages"][0]["content"], answer_message(HARD, state["found"]))


def test_the_strong_answer_runs_once_after_all_branches(replay: ReplayFactory) -> None:
    r = replay("hard", "split_three", "answer_strong")  # a 4th call would have no response
    build_graph(r.client, CHUNKS).invoke({"question": HARD})
    assert len(r.requests) == 3


def test_an_empty_split_still_gets_an_answer(replay: ReplayFactory) -> None:
    r = replay("hard", "split_none", "answer_strong")
    state = build_graph(r.client, CHUNKS).invoke({"question": HARD})
    assert state["model"] == STRONG_MODEL
    assert "compaction#0" in ids(state["found"]), "with no parts, search the whole question"


def test_the_graph_has_the_nodes_and_branches(replay: ReplayFactory) -> None:
    graph = build_graph(replay().client, CHUNKS).get_graph()
    assert set(graph.nodes) == {
        "__start__",
        "classify",
        "answer_fast",
        "split",
        "search",
        "answer_strong",
        "__end__",
    }
    edges = {(e.source, e.target, e.conditional) for e in graph.edges}
    assert edges == {
        ("__start__", "classify", False),
        ("classify", "answer_fast", True),
        ("classify", "split", True),
        ("split", "search", True),
        ("search", "answer_strong", False),
        ("answer_fast", "__end__", False),
        ("answer_strong", "__end__", False),
    }, "list the branch targets: ['answer_fast', 'split'] and ['search']"
