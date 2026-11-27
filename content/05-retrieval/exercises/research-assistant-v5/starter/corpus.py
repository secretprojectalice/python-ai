"""The bundled corpus and a keyword search over any texts.

Given. You don't need to edit this file.
"""

import re
from dataclasses import dataclass
from pathlib import Path

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "before",
    "do",
    "does",
    "for",
    "how",
    "in",
    "is",
    "it",
    "much",
    "of",
    "on",
    "should",
    "the",
    "to",
    "what",
    "when",
    "why",
    "with",
}


@dataclass
class Document:
    id: str  # the file name without .md, e.g. "prompt-caching"
    title: str  # from the front matter, e.g. "Prompt caching"
    text: str  # the Markdown body, without the front matter


def load_corpus(folder: Path) -> list[Document]:
    """Every article in the folder, sorted by id."""
    docs = []
    for path in sorted(folder.glob("*.md")):
        _, front, body = path.read_text().split("---\n", 2)
        title = re.search(r"^title:\s*(.+)$", front, re.MULTILINE)
        name = title.group(1).strip() if title else path.stem
        docs.append(Document(path.stem, name, body.strip()))
    return docs


def keyword_search(texts: dict[str, str], query: str, k: int) -> list[str]:
    """The ids of the k texts that contain the most query words, each counted once.

    Whole words only, ignoring case and STOP_WORDS. Ties go to the shorter text, then the id.

    >>> keyword_search({"a": "cache the prompt", "b": "a tool"}, "What is a prompt cache?", 1)
    ['a']
    """
    query_words = {w for w in re.findall(r"\w+", query.lower()) if w not in STOP_WORDS}
    scored = []
    for id_, text in texts.items():
        score = len(query_words & set(re.findall(r"\w+", text.lower())))
        if score:
            scored.append((-score, len(text), id_))
    return [id_ for _, _, id_ in sorted(scored)[:k]]


def words(text: str) -> int:
    """How many words a text has: `len(text.split())`."""
    return len(text.split())
