"""Split corpus documents into chunks for retrieval."""

import re
from dataclasses import dataclass

from corpus import Document, words  # noqa: F401 (you'll use words)

MAX_WORDS = 80  # small, because the corpus articles are short (about 250 words each)


@dataclass
class Chunk:
    id: str  # "<doc id>#<n>", numbered from 0 across the whole document
    doc_id: str
    title: str  # the document's title
    heading: str  # the section's heading
    text: str  # "<title> > <heading>", a blank line, then the chunk's body


# --- Given: plain-Python splitting ------------------------------------------------------------


def split_sections(text: str) -> list[tuple[str, str]]:
    """(heading, body) for each section. Text before the first heading is "Introduction".

    Headings are Markdown lines starting with "#" characters and a space. Bodies are stripped;
    sections with an empty body are left out.

    >>> split_sections("Intro text.\\n\\n## Size\\n\\nSmall is precise.")
    [('Introduction', 'Intro text.'), ('Size', 'Small is precise.')]
    """
    sections, heading, lines = [], "Introduction", []
    for line in text.splitlines():
        match = re.match(r"#{1,6} (.+)", line)
        if match:
            sections.append((heading, "\n".join(lines).strip()))
            heading, lines = match.group(1).strip(), []
        else:
            lines.append(line)
    sections.append((heading, "\n".join(lines).strip()))
    return [(h, body) for h, body in sections if body]


def split_paragraphs(body: str) -> list[str]:
    """Paragraphs are separated by blank lines.

    >>> split_paragraphs("One.\\n\\nTwo. Three.")
    ['One.', 'Two. Three.']
    """
    return [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]


def last_sentence(text: str) -> str:
    """The text after the last ".", "!" or "?" that is followed by a space.

    >>> last_sentence("One. Two is here.")
    'Two is here.'
    """
    return re.split(r"(?<=[.!?])\s+", text.strip())[-1]


# --- Yours ------------------------------------------------------------------------------------


def chunk_document(doc: Document, max_words: int = MAX_WORDS, overlap: bool = True) -> list[Chunk]:
    # TODO: one chunk per section; pack a long section's paragraphs into several chunks of at
    # most max_words; with overlap, start each later chunk of a section with the previous
    # chunk's last sentence; text starts with "<title> > <heading>" and a blank line.
    # See exercise.md for the exact rules.
    raise NotImplementedError
