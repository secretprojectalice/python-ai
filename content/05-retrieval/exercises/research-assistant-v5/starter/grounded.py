"""Search results the API can cite, and the citations read back.

Given: lesson 5.4's reference solution, plus GROUNDED_RULE. You don't need to edit this file.
"""

from dataclasses import dataclass
from typing import Any

from anthropic.types import Message
from chunks import Chunk

# Add this to the system prompt instead of v2's CITATION_RULE.
GROUNDED_RULE = (
    "For questions about AI agents, search the library with search_corpus first and answer only "
    "from the passages it returns; the API attaches the citations, so don't write ids yourself. "
    "If the passages don't answer the question, say that the library doesn't cover it instead "
    "of answering from your own knowledge."
)
NOT_FOUND = "No passages found."


@dataclass
class Answer:
    text: str  # the answer, with " [n]" after each cited part
    sources: list[str]  # "[n] <source>: <cited text>", in the order of n
    grounded: bool  # True if the answer cites at least one passage


def paragraphs(chunk: Chunk) -> list[str]:
    """The chunk's body as paragraphs, without the "<title> > <heading>" line."""
    body = chunk.text.split("\n\n", 1)[1]
    return body.split("\n\n")


def to_search_results(chunks: list[Chunk]) -> list[dict[str, Any]] | str:
    """One search_result block per chunk, citations enabled; NOT_FOUND for no chunks."""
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
    """The answer's text with " [n]" after each cited part, the numbered sources, grounded."""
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
