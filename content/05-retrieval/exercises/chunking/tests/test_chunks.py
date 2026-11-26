import os
from pathlib import Path

from chunks import Chunk, chunk_document
from corpus import Document, load_corpus
from textcheck import check_text

CACHING = Document(
    "prompt-caching",
    "Prompt caching",
    "Agents resend the same prompt.\n\n"
    "## How it works\n\nMark a point as cacheable.\n\n"
    "## Things to watch\n\nCaches expire. Check the usage fields.",
)
# One section, three paragraphs of 4, 6 and 3 words.
LONG = Document(
    "overlap",
    "Overlap",
    "## Why\n\nAnswers straddle chunk boundaries.\n\n"
    "Overlap repeats one sentence. It helps.\n\n"
    "Keep it small.",
)


def test_each_section_becomes_one_chunk() -> None:
    chunks = chunk_document(CACHING)
    assert [c.heading for c in chunks] == ["Introduction", "How it works", "Things to watch"]
    assert chunks[1] == Chunk(
        id="prompt-caching#1",
        doc_id="prompt-caching",
        title="Prompt caching",
        heading="How it works",
        text="Prompt caching > How it works\n\nMark a point as cacheable.",
    )


def test_text_before_the_first_heading_is_the_introduction() -> None:
    check_text(
        chunk_document(CACHING)[0].text,
        "Prompt caching > Introduction\n\nAgents resend the same prompt.",
    )


def test_ids_are_numbered_from_0_across_the_whole_document() -> None:
    doc = Document("d", "D", "## A\n\nOne two.\n\nThree four.\n\n## B\n\nFive six.")
    chunks = chunk_document(doc, max_words=2, overlap=False)
    ids = [c.id for c in chunks]
    assert ids == ["d#0", "d#1", "d#2"], "number across the document, not per section"
    assert [c.heading for c in chunks] == ["A", "A", "B"]


def test_paragraphs_are_packed_up_to_max_words() -> None:
    # 4 + 6 = 10 words fit in 10; the third paragraph would make 13.
    chunks = chunk_document(LONG, max_words=10, overlap=False)
    check_text(
        chunks[0].text,
        "Overlap > Why\n\nAnswers straddle chunk boundaries.\n\n"
        "Overlap repeats one sentence. It helps.",
    )
    check_text(chunks[1].text, "Overlap > Why\n\nKeep it small.")


def test_a_paragraph_that_would_go_over_max_words_starts_a_new_chunk() -> None:
    chunks = chunk_document(LONG, max_words=8, overlap=False)
    assert len(chunks) == 3, "4 + 6 = 10 and 6 + 3 = 9 are both over 8: one chunk per paragraph"


def test_a_paragraph_longer_than_max_words_stays_whole() -> None:
    chunks = chunk_document(LONG, max_words=2, overlap=False)
    check_text(chunks[1].text, "Overlap > Why\n\nOverlap repeats one sentence. It helps.")


def test_a_later_chunk_starts_with_the_previous_chunks_last_sentence() -> None:
    chunks = chunk_document(LONG, max_words=5)
    check_text(chunks[0].text, "Overlap > Why\n\nAnswers straddle chunk boundaries.")
    check_text(
        chunks[1].text,
        "Overlap > Why\n\nAnswers straddle chunk boundaries. "
        "Overlap repeats one sentence. It helps.",
    )
    check_text(chunks[2].text, "Overlap > Why\n\nIt helps. Keep it small.")


def test_overlap_never_crosses_a_heading() -> None:
    chunks = chunk_document(CACHING)
    check_text(
        chunks[2].text, "Prompt caching > Things to watch\n\nCaches expire. Check the usage fields."
    )


def test_every_corpus_document_is_chunked() -> None:
    docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
    caching = chunk_document(next(d for d in docs if d.id == "prompt-caching"))
    assert "Prefix matching is exact" in [c.heading for c in caching]
    for doc in docs:
        chunks = chunk_document(doc)
        assert chunks, f"{doc.id} has no chunks"
        assert [c.id for c in chunks] == [f"{doc.id}#{n}" for n in range(len(chunks))]
        for c in chunks:
            assert c.text.startswith(f"{doc.title} > {c.heading}\n\n"), c.id
