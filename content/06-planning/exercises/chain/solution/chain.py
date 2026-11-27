"""A prompt chain with a gate: write an outline, check it in code, then write the article."""

from typing import Any, TypedDict

from anthropic import Anthropic
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

# --- Given ----------------------------------------------------------------------------------


class ChainState(TypedDict, total=False):
    topic: str  # the input
    outline: str  # set by the "outline" node
    article: str  # set by the "write" node
    reason: str  # set by the "reject" node


OUTLINE_PROMPT = (
    "Write an outline for a short article about the topic you are given: 3 to 5 lines, each "
    "starting with '- '. Reply with the outline only."
)
WRITE_PROMPT = (
    "Write a short article of at most 150 words that follows the outline you are given, one "
    "paragraph per outline line. Plain text, no headings."
)
MAX_TOKENS = 600
MIN_LINES = 3
MAX_LINES = 5


def ask(client: Anthropic, model: str, system: str, text: str) -> str:
    """One model call: the system prompt, one user message, the reply's text."""
    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": text}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


def write_message(topic: str, outline: str) -> str:
    """The user message of the "write" step.

    >>> print(write_message("Caching", "- What\\n- Why"))
    Topic: Caching
    <BLANKLINE>
    Outline:
    - What
    - Why
    """
    return f"Topic: {topic}\n\nOutline:\n{outline}"


def make_reject_node(min_lines: int, max_lines: int) -> Any:
    """The "reject" node: it ends the chain with a reason instead of an article."""

    def reject(state: ChainState) -> ChainState:
        return {"reason": f"The outline needs {min_lines} to {max_lines} lines starting with '- '."}

    return reject


# --- Yours ----------------------------------------------------------------------------------


def outline_ok(outline: str, min_lines: int = MIN_LINES, max_lines: int = MAX_LINES) -> bool:
    lines = [line.strip() for line in outline.splitlines() if line.strip()]
    return min_lines <= len(lines) <= max_lines and all(line.startswith("- ") for line in lines)


def build_chain(
    client: Anthropic, model: str, min_lines: int = MIN_LINES, max_lines: int = MAX_LINES
) -> CompiledStateGraph:  # type: ignore[type-arg]
    def outline(state: ChainState) -> ChainState:
        return {"outline": ask(client, model, OUTLINE_PROMPT, state["topic"])}

    def write(state: ChainState) -> ChainState:
        text = write_message(state["topic"], state["outline"])
        return {"article": ask(client, model, WRITE_PROMPT, text)}

    def gate(state: ChainState) -> str:
        return "write" if outline_ok(state["outline"], min_lines, max_lines) else "reject"

    graph = StateGraph(ChainState)
    graph.add_node("outline", outline)
    graph.add_node("write", write)
    graph.add_node("reject", make_reject_node(min_lines, max_lines))
    graph.add_edge(START, "outline")
    graph.add_conditional_edges("outline", gate, ["write", "reject"])
    graph.add_edge("write", END)
    graph.add_edge("reject", END)
    return graph.compile()
