---
id: m5-chunking
lesson: m5-chunking
title: Chunk the corpus
timeout_s: 60
hints:
  - "Per section, first build the groups of paragraphs: start `groups: list[list[str]] = []`; for each paragraph, if `groups` is not empty and `words(\"\\n\\n\".join([*groups[-1], paragraph])) <= max_words`, append it to `groups[-1]`, otherwise append `[paragraph]`."
  - "Then turn each group into a chunk: `packed = \"\\n\\n\".join(group)`. Keep `previous = \"\"` per section; with overlap and a non-empty `previous`, the body is `f\"{last_sentence(previous)} {packed}\"`. Then `previous = packed`."
  - "The id uses `len(chunks)` before appending: `f\"{doc.id}#{len(chunks)}\"`, with one `chunks` list for the whole document."
---
Split a corpus document into chunks a search can find and a model can read on its own. You write one function, `chunk_document`; the splitting helpers are given.

Given:
- `corpus.py`: `Document(id, title, text)`, `load_corpus(folder)`, `keyword_search(texts, query, k)`, and `words(text)`, which counts words as `len(text.split())`.
- `chunks.py`: `Chunk`, `MAX_WORDS = 80`, and three helpers:

| Call | Result |
|---|---|
| `split_sections("Intro.\n\n## Size\n\nSmall.")` | `[("Introduction", "Intro."), ("Size", "Small.")]` |
| `split_paragraphs("One.\n\nTwo. Three.")` | `["One.", "Two. Three."]` |
| `last_sentence("One. Two is here.")` | `"Two is here."` |

### Where you write code

Only in `chunks.py`, in the body of `chunk_document` at the bottom (replace the `# TODO` and `raise NotImplementedError`). Everything above the `# --- Yours ---` line is already written: don't change it, call it.

How the pieces fit, for one document:

```
doc.text
  |  split_sections(doc.text)        given
  v
[("Introduction", "..."), ("How it works", "..."), ...]
  |  for each (heading, body):
  |    split_paragraphs(body)        given      -> ["para 1", "para 2", "para 3"]
  |    pack into groups              yours, 1.  -> [["para 1", "para 2"], ["para 3"]]
  |    one Chunk per group           yours, 2-4 (overlap uses last_sentence, given)
  v
list[Chunk] for the whole document   returned
```

For example, this document (each section has one short paragraph, so each becomes one chunk):

```python
doc = Document(
    "prompt-caching",
    "Prompt caching",
    "Agents resend the same prompt.\n\n## How it works\n\nMark a point as cacheable.",
)

split_sections(doc.text)
# [("Introduction", "Agents resend the same prompt."), ("How it works", "Mark a point as cacheable.")]

chunk_document(doc)
# [Chunk(id="prompt-caching#0", doc_id="prompt-caching", title="Prompt caching",
#        heading="Introduction", text="Prompt caching > Introduction\n\nAgents resend the same prompt."),
#  Chunk(id="prompt-caching#1", doc_id="prompt-caching", title="Prompt caching",
#        heading="How it works", text="Prompt caching > How it works\n\nMark a point as cacheable.")]
```

### Your task: `chunk_document(doc, max_words=MAX_WORDS, overlap=True) -> list[Chunk]`

Go through `split_sections(doc.text)` in order. For each `(heading, body)`:

1. **Pack the paragraphs** (`split_paragraphs(body)`) into groups, in order. A paragraph joins the current group if the group's paragraphs plus this one, joined with `"\n\n"`, have at most `max_words` words (`words(...)`). Otherwise it starts a new group. A paragraph that alone has more than `max_words` words gets a group of its own and is never cut.
2. **One chunk per group.** Its body is the group's paragraphs joined with `"\n\n"`.
3. **Overlap:** if `overlap` is true, every chunk after the first **in the same section** starts with `last_sentence(...)` of the previous chunk's body (without its own overlap), then a space, then its body. The first chunk of a section never gets overlap: a sentence from another heading would only add noise. `max_words` limits the packed paragraphs; the overlap sentence comes on top.
4. **The chunk:**
   - `id`: `"<doc.id>#<n>"`, where `n` counts from 0 across the **whole document**, not per section;
   - `doc_id`, `title`: from the document; `heading`: the section's;
   - `text`: `"<title> > <heading>"`, a blank line, then the body (with overlap, if any).

Example, with `max_words=5` and one section `## Why` holding three paragraphs of 4, 6 and 3 words:

```
Chunk(id="overlap#0", heading="Why",
      text="Overlap > Why\n\nAnswers straddle chunk boundaries.")
Chunk(id="overlap#1", heading="Why",
      text="Overlap > Why\n\nAnswers straddle chunk boundaries. Overlap repeats one sentence. It helps.")
Chunk(id="overlap#2", heading="Why",
      text="Overlap > Why\n\nIt helps. Keep it small.")
```

(The second paragraph has 6 words, over 5, so it stays whole in a chunk of its own.)

**Run** chunks the whole corpus and asks three questions with the same keyword search over whole documents and over chunks, printing what would go to the model. **Check** runs the hidden tests.
