"""Citations the answer can be checked against: which cited sources were really read."""

import re

# Given: add this to the system prompt, so answers cite sources in a form code can check.
CITATION_RULE = (
    "Cite every document you used right after the sentence it supports, as its id in square "
    "brackets, for example [prompt-caching] or [https://example.com/page]. Only cite documents "
    "you read with read_document, never ones you only saw in search results."
)

# Given: one citation, "[id]". group(1) is the id: a corpus id or a URL.
CITATION = re.compile(r"\[([a-z0-9][a-z0-9-]*|https?://[^\]\s]+)\]")


def check_citations(text: str, read_ids: set[str]) -> tuple[list[str], list[str]]:
    """Split the ids cited in `text` into (sources, unverified)."""
    # TODO: see the task: find every citation with CITATION, keep each id once in order of
    # first appearance, and split them into ids in read_ids and ids that aren't.
    raise NotImplementedError
