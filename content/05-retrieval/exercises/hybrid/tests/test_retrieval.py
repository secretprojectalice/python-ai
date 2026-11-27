from collections.abc import Callable

from chunks import Chunk
from conftest import Replay
from retrieval import (
    RERANK_MAX_TOKENS,
    RERANK_PROMPT,
    SCHEMA,
    fuse,
    hit_rate,
    rerank,
    rerank_message,
)

ReplayFactory = Callable[..., Replay]
EVAL = [("q1", "caching"), ("q2", "tools"), ("q3", "memory")]


def searcher(results: dict[str, list[str]]) -> Callable[[str], list[str]]:
    return lambda question: results[question]


# --- hit_rate -------------------------------------------------------------------------------


def test_hit_rate_counts_questions_whose_document_is_in_the_top_k() -> None:
    search = searcher({"q1": ["caching#2", "x#0"], "q2": ["x#0", "tools#1"], "q3": ["x#1"]})
    assert hit_rate(EVAL, search, 2) == 2 / 3


def test_only_the_first_k_results_count() -> None:
    search = searcher({"q1": ["caching#2"], "q2": ["x#0", "tools#1"], "q3": ["x#1"]})
    assert hit_rate(EVAL, search, 1) == 1 / 3, "tools#1 is second: it doesn't count for k=1"


def test_any_chunk_of_the_document_is_a_hit() -> None:
    search = searcher({"q1": ["caching#7"]})
    assert hit_rate([("q1", "caching")], search, 3) == 1.0, "the doc id is the part before '#'"


def test_a_document_id_that_only_starts_the_same_is_not_a_hit() -> None:
    search = searcher({"q1": ["caching-costs#0"]})
    assert hit_rate([("q1", "caching")], search, 3) == 0.0, "compare the whole doc id"


def test_an_empty_eval_set_scores_zero() -> None:
    assert hit_rate([], searcher({}), 3) == 0.0


# --- fuse -----------------------------------------------------------------------------------


def test_fuse_adds_one_over_k_plus_rank_from_each_ranking() -> None:
    # b: 1/62 + 1/61, a: 1/61, c: 1/62
    assert fuse([["a", "b"], ["b", "c"]]) == ["b", "a", "c"]


def test_fuse_breaks_ties_by_id() -> None:
    assert fuse([["b", "a"], ["a", "b"]]) == ["a", "b"], "a and b both get 1/61 + 1/62"


def test_fuse_uses_the_given_k() -> None:
    rankings = [["a", "p", "q", "b"], ["r", "s", "t", "b"]]
    # k=1: a gets 1/2, b gets 1/5 + 1/5 = 2/5: a is first.
    assert fuse(rankings, k=1)[0] == "a"
    # k=60: a gets 1/61, b gets 2/64: b is first. A larger k favours agreement between lists.
    assert fuse(rankings)[0] == "b"


def test_fuse_of_nothing_is_empty() -> None:
    assert fuse([]) == []
    assert fuse([[], []]) == []


# --- rerank ---------------------------------------------------------------------------------


def chunk(id_: str, text: str) -> Chunk:
    return Chunk(id=id_, doc_id=id_.split("#")[0], title="T", heading="H", text=text)


CHUNKS = [
    chunk("caching#0", "The cache keeps a prefix."),
    chunk("caching#1", "Cache the tool list."),
    chunk("tools#0", "A tool has a name."),
]


def ids(chunks: list[Chunk]) -> list[str]:
    return [c.id for c in chunks]


def test_rerank_sends_one_structured_output_request(replay: ReplayFactory) -> None:
    r = replay("ranked")
    rerank(r.client, "claude-haiku-5-5", "What is a tool?", CHUNKS, keep=2)
    [request] = r.requests
    assert request["model"] == "claude-haiku-5-5"
    assert request["max_tokens"] == RERANK_MAX_TOKENS
    assert request["system"] == RERANK_PROMPT
    assert request["output_config"] == {"format": {"type": "json_schema", "schema": SCHEMA}}
    assert request["messages"] == [
        {"role": "user", "content": rerank_message("What is a tool?", CHUNKS)}
    ]


def test_rerank_returns_the_models_order_cut_to_keep(replay: ReplayFactory) -> None:
    r = replay("ranked")
    result = rerank(r.client, "claude-haiku-5-5", "What is a tool?", CHUNKS, keep=2)
    assert ids(result) == ["tools#0", "caching#1"]


def test_unknown_and_repeated_ids_are_dropped_and_missing_chunks_follow(
    replay: ReplayFactory,
) -> None:
    r = replay("messy")  # ["memory#9", "tools#0", "tools#0"]
    result = rerank(r.client, "claude-haiku-5-5", "What is a tool?", CHUNKS, keep=3)
    assert ids(result) == ["tools#0", "caching#0", "caching#1"], (
        "drop memory#9 (not a candidate) and the second tools#0; the chunks the model left out "
        "follow in their original order"
    )


def test_a_cut_off_answer_keeps_the_original_order(replay: ReplayFactory) -> None:
    r = replay("cut_off")
    result = rerank(r.client, "claude-haiku-5-5", "What is a tool?", CHUNKS, keep=2)
    assert ids(result) == ["caching#0", "caching#1"], "max_tokens: the first `keep`, as given"


def test_an_answer_that_isnt_valid_json_keeps_the_original_order(replay: ReplayFactory) -> None:
    r = replay("not_json")
    result = rerank(r.client, "claude-haiku-5-5", "What is a tool?", CHUNKS, keep=2)
    assert ids(result) == ["caching#0", "caching#1"], "catch pydantic's ValidationError"


def test_no_chunks_means_no_call(replay: ReplayFactory) -> None:
    r = replay()
    assert rerank(r.client, "claude-haiku-5-5", "What is a tool?", [], keep=3) == []
    assert r.requests == []
