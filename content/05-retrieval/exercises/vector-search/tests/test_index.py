from chunks import Chunk
from embed import Kind
from index import SEARCH_DESCRIPTION, VectorIndex, search_tool
from textcheck import check_text
from tools import call_tool


class FakeEmbed:
    """Three topics, one number each: how often the text says cache, tool and memory."""

    def __init__(self) -> None:
        self.calls: list[tuple[Kind, list[str]]] = []

    def __call__(self, texts: list[str], kind: Kind) -> list[list[float]]:
        self.calls.append((kind, list(texts)))
        return [[float(t.count(w)) for w in ("cache", "tool", "memory")] for t in texts]


def chunk(id_: str, text: str) -> Chunk:
    return Chunk(id=id_, doc_id=id_.split("#")[0], title="T", heading="H", text=text)


CACHE = chunk("caching#0", "The cache keeps a prefix.")  # [1, 0, 0]
TOOLS = chunk("tools#0", "A tool has a name.")  # [0, 1, 0]
TOOL_LIST = chunk("caching#1", "Cache the tool list.")  # [0, 1, 0]: "Cache" is capitalized
MEMORY = chunk("memory#0", "Memory lasts.")  # [0, 0, 0]: "Memory" is capitalized


def make(*chunks: Chunk) -> tuple[VectorIndex, FakeEmbed]:
    embed = FakeEmbed()
    index = VectorIndex(embed)
    index.add(list(chunks))
    return index, embed


def test_add_embeds_all_texts_in_one_passage_call() -> None:
    index, embed = make(CACHE, TOOLS)
    assert embed.calls == [("passage", [CACHE.text, TOOLS.text])], "one call, kind 'passage'"
    assert index.chunks == [CACHE, TOOLS]
    assert index.vectors == [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]


def test_add_appends_to_what_is_already_there() -> None:
    index, _ = make(CACHE)
    index.add([TOOLS])
    assert index.chunks == [CACHE, TOOLS]
    assert len(index.vectors) == 2


def test_adding_no_chunks_makes_no_call() -> None:
    index, embed = make()
    assert embed.calls == [], "add([]) should not call embed"


def test_search_embeds_the_query_with_kind_query() -> None:
    index, embed = make(CACHE)
    index.search("cache?", 1)
    assert embed.calls[-1] == ("query", ["cache?"])


def test_search_returns_the_best_k_with_scores() -> None:
    index, _ = make(TOOLS, CACHE)
    results = index.search("how does the cache work?", 1)  # [1, 0, 0]
    assert [(c.id, round(s, 3)) for c, s in results] == [("caching#0", 1.0)]


def test_results_are_best_first_and_ties_go_to_the_smaller_id() -> None:
    index, _ = make(CACHE, TOOLS, TOOL_LIST)
    results = index.search("which tool?", 3)  # [0, 1, 0]: TOOL_LIST and TOOLS score 1.0
    assert [c.id for c, _ in results] == ["caching#1", "tools#0", "caching#0"]
    assert [round(s, 3) for _, s in results] == [1.0, 1.0, 0.0]


def test_k_larger_than_the_index_returns_everything() -> None:
    index, _ = make(CACHE, MEMORY)
    assert len(index.search("cache", 10)) == 2


def test_an_empty_index_returns_nothing_without_embedding() -> None:
    index, embed = make()
    assert index.search("cache", 3) == []
    assert embed.calls == [], "nothing to compare with: don't embed the query"


def test_the_search_tool_spec() -> None:
    index, _ = make(CACHE)
    tool = search_tool(index)
    assert tool.spec() == {
        "name": "search_corpus",
        "description": SEARCH_DESCRIPTION,
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    }
    assert tool.read_only, "searching changes nothing: read_only=True"


def test_the_search_tool_returns_the_top_3_with_ids() -> None:
    index, _ = make(CACHE, TOOLS, TOOL_LIST, MEMORY)
    content, is_error = call_tool({"t": search_tool(index)}, "t", {"query": "the cache"})
    assert not is_error
    check_text(
        content,
        "[caching#0]\nThe cache keeps a prefix.\n\n"
        "[caching#1]\nCache the tool list.\n\n"
        "[memory#0]\nMemory lasts.",
    )


def test_the_search_tool_on_an_empty_index() -> None:
    index, _ = make()
    content, _ = call_tool({"t": search_tool(index)}, "t", {"query": "cache"})
    check_text(content, "No passages: the index is empty.")
