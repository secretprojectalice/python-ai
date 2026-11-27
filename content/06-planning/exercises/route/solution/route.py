"""Routing and parallel steps: easy questions to a cheap model, hard ones split and searched in
parallel, then answered by a capable model."""

import operator
from typing import Annotated, Any, Literal, TypedDict

from anthropic import Anthropic
from bm25 import bm25_search
from chunks import Chunk
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send
from pydantic import BaseModel

FAST_MODEL = "claude-haiku-5-5"  # classify, split, and answer easy questions
STRONG_MODEL = "claude-sonnet-5-5"  # answer hard questions
MAX_TOKENS = 800
PER_PART = 2  # passages each search adds to the notes


class SearchInput(TypedDict):
    """What one search branch gets: a single sub-question."""

    part: str


# --- Given: the nodes that call the model or search -----------------------------------------

CLASSIFY_PROMPT = (
    "Label the user's question about AI agents. 'easy': a definition or a single fact. 'hard': "
    "it compares things, asks for trade-offs, or needs several facts combined."
)
SPLIT_PROMPT = (
    "Split the user's question into 2 to 4 short, independent search queries that together "
    "cover it."
)
ANSWER_PROMPT = (
    "Answer the question about AI agents in at most 120 words. If notes are given, base the "
    "answer on them."
)


class Level(BaseModel):
    level: Literal["easy", "hard"]


class Parts(BaseModel):
    parts: list[str]


LEVEL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"level": {"type": "string", "enum": ["easy", "hard"]}},
    "required": ["level"],
    "additionalProperties": False,
}
PARTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"parts": {"type": "array", "items": {"type": "string"}}},
    "required": ["parts"],
    "additionalProperties": False,
}


def structured(
    client: Anthropic, system: str, text: str, schema: dict[str, Any], model: type[BaseModel]
) -> Any:
    """One FAST_MODEL call with structured output (lesson 1.3), parsed into `model`."""
    response = client.messages.create(
        model=FAST_MODEL,
        max_tokens=300,
        system=system,
        output_config={"format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": text}],
    )
    raw = "".join(block.text for block in response.content if block.type == "text")
    return model.model_validate_json(raw)


def make_classify_node(client: Anthropic) -> Any:
    """Sets level: "easy" or "hard"."""

    def classify(state: "RouteState") -> "RouteState":
        return {
            "level": structured(
                client, CLASSIFY_PROMPT, state["question"], LEVEL_SCHEMA, Level
            ).level
        }

    return classify


def make_split_node(client: Anthropic) -> Any:
    """Sets parts: the sub-questions."""

    def split(state: "RouteState") -> "RouteState":
        return {
            "parts": structured(client, SPLIT_PROMPT, state["question"], PARTS_SCHEMA, Parts).parts
        }

    return split


def make_search_node(chunks: list[Chunk]) -> Any:
    """One branch: BM25 over the chunks for its sub-question; adds PER_PART notes to found."""
    texts = {chunk.id: chunk.text for chunk in chunks}

    def search(state: SearchInput) -> "RouteState":
        ids = bm25_search(texts, state["part"], PER_PART)
        return {"found": [f"[{id_}] {texts[id_]}" for id_ in ids]}

    return search


def answer_message(question: str, found: list[str]) -> str:
    """The answer step's user message: the question, then the notes if there are any."""
    if not found:
        return question
    return f"Question: {question}\n\nNotes:\n\n" + "\n\n".join(found)


def make_answer_node(client: Anthropic, model: str) -> Any:
    """Sets answer and model (which model answered)."""

    def answer(state: "RouteState") -> "RouteState":
        response = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=ANSWER_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": answer_message(state["question"], state.get("found", [])),
                }
            ],
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        return {"answer": text, "model": model}

    return answer


# --- Yours ----------------------------------------------------------------------------------


class RouteState(TypedDict, total=False):
    question: str  # the input
    level: str  # set by "classify"
    parts: list[str]  # set by "split"
    found: Annotated[list[str], operator.add]  # every search branch adds its notes
    answer: str  # set by an answer node
    model: str  # set by an answer node


def route(state: RouteState) -> str:
    return "answer_fast" if state["level"] == "easy" else "split"


def fan_out(state: RouteState) -> list[Any]:
    parts = state.get("parts") or [state["question"]]
    return [Send("search", {"part": part}) for part in parts]


def build_graph(client: Anthropic, chunks: list[Chunk]) -> CompiledStateGraph:  # type: ignore[type-arg]
    graph = StateGraph(RouteState)
    graph.add_node("classify", make_classify_node(client))
    graph.add_node("answer_fast", make_answer_node(client, FAST_MODEL))
    graph.add_node("split", make_split_node(client))
    graph.add_node("search", make_search_node(chunks))
    graph.add_node("answer_strong", make_answer_node(client, STRONG_MODEL))
    graph.add_edge(START, "classify")
    graph.add_conditional_edges("classify", route, ["answer_fast", "split"])
    graph.add_conditional_edges("split", fan_out, ["search"])
    graph.add_edge("search", "answer_strong")
    graph.add_edge("answer_fast", END)
    graph.add_edge("answer_strong", END)
    return graph.compile()
