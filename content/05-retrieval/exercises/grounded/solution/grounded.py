"""Grounded answers: search results the API can cite, and the citations read back."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from anthropic import Anthropic
from anthropic.types import Message
from chunks import Chunk

Search = Callable[[str], list[Chunk]]  # a query in, the best chunks out

# --- Given: the prompt, the tool and the loop ------------------------------------------------

GROUNDED_PROMPT = (
    "You answer questions about building AI agents. Always search the documents first with "
    "search_corpus, and answer only from the passages it returns. If the passages don't answer "
    "the question, say that the documents don't cover it, and don't answer from your own "
    "knowledge."
)
NOT_FOUND = "No passages found."
MAX_TOKENS = 1024
MAX_TURNS = 4
SEARCH_TOOL: dict[str, Any] = {
    "name": "search_corpus",
    "description": (
        "Search the documents about building AI agents. Returns the most relevant passages, "
        "which you can cite."
    ),
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "What to look for"}},
        "required": ["query"],
    },
}


@dataclass
class Answer:
    text: str  # the answer, with " [n]" after each cited part
    sources: list[str]  # "[n] <source>: <cited text>", in the order of n
    grounded: bool  # True if the answer cites at least one passage


def paragraphs(chunk: Chunk) -> list[str]:
    """The chunk's body as paragraphs, without the "<title> > <heading>" line.

    >>> paragraphs(Chunk("a#0", "a", "A", "H", "A > H\\n\\nOne.\\n\\nTwo."))
    ['One.', 'Two.']
    """
    body = chunk.text.split("\n\n", 1)[1]
    return body.split("\n\n")


def ask(client: Anthropic, model: str, question: str, search: Search) -> Message:
    """Run the tool loop; the tool's results go through your to_search_results."""
    messages: list[dict[str, Any]] = [{"role": "user", "content": question}]
    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=GROUNDED_PROMPT,
            tools=[SEARCH_TOOL],
            messages=messages,  # type: ignore[arg-type]
        )
        if response.stop_reason != "tool_use":
            return response
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                chunks = search(str(block.input["query"]))  # type: ignore[index]
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": to_search_results(chunks),
                    }
                )
        messages.append({"role": "user", "content": results})
    raise RuntimeError(f"no answer after {MAX_TURNS} model calls")


# --- Yours ----------------------------------------------------------------------------------


def to_search_results(chunks: list[Chunk]) -> list[dict[str, Any]] | str:
    if not chunks:
        return NOT_FOUND
    return [
        {
            "type": "search_result",
            "source": chunk.id,
            "title": f"{chunk.title} > {chunk.heading}",
            "content": [{"type": "text", "text": p} for p in paragraphs(chunk)],
            "citations": {"enabled": True},
        }
        for chunk in chunks
    ]


def cited_answer(response: Message) -> Answer:
    text = ""
    numbers: dict[tuple[str, str], int] = {}
    for block in response.content:
        if block.type != "text":
            continue
        text += block.text
        added: list[int] = []
        for citation in block.citations or []:
            if citation.type != "search_result_location":
                continue
            key = (citation.source, citation.cited_text)
            if key not in numbers:
                numbers[key] = len(numbers) + 1
            if numbers[key] not in added:
                added.append(numbers[key])
        text += "".join(f" [{n}]" for n in added)
    sources = [f"[{n}] {source}: {cited}" for (source, cited), n in numbers.items()]
    return Answer(text=text, sources=sources, grounded=bool(numbers))
