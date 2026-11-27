---
id: m5-grounded
lesson: m5-grounded-answers
title: Grounded answers with citations
timeout_s: 180
hints:
  - "Follow the Step by step part under each function: the code goes into the function body in that order, with the indentation shown."
  - "A test fails? Read its name and message: it says which rule broke (for example a repeated passage, or citations not enabled)."
---
Give the model search results it can cite, and turn its citations into an answer with numbered sources. All your code is in `grounded.py`, in the two function bodies under the `# --- Yours` line: replace each `# TODO` and `raise NotImplementedError`. Each function has a spec (what it must do) and a **Step by step** part (the code, piece by piece, with why).

Given:
- `index.py`: lesson 5.2's `VectorIndex`; `chunks.py`, `corpus.py`, `embed.py` as before.
- In `grounded.py`: `GROUNDED_PROMPT` (answer only from the passages), `SEARCH_TOOL`, `NOT_FOUND = "No passages found."`, the `Answer` dataclass (`text`, `sources`, `grounded`), and two helpers:

| Call | Result |
|---|---|
| `paragraphs(chunk)` for the text `"A > H\n\nOne.\n\nTwo."` | `["One.", "Two."]` (the body, without the "title > heading" line) |
| `ask(client, model, question, search)` | runs the tool loop and returns the final `Message`; each `search_corpus` call's result goes through your `to_search_results` |

### 1. `to_search_results(chunks) -> list[dict] | str`

The content of one `tool_result`: one `search_result` block per chunk, in the order given. For this chunk:

```python
Chunk(
    id="caching#1",
    doc_id="caching",
    title="Prompt caching",
    heading="How it works",
    text="Prompt caching > How it works\n\nMark a point as cacheable.\n\nReads cost a tenth.",
)
```

the block is:

```python
{
    "type": "search_result",
    "source": "caching#1",  # the chunk id
    "title": "Prompt caching > How it works",  # title, " > ", heading
    "content": [  # one text block per paragraph
        {"type": "text", "text": "Mark a point as cacheable."},
        {"type": "text", "text": "Reads cost a tenth."},
    ],
    "citations": {"enabled": True},  # off by default
}
```

No chunks: return the string `NOT_FOUND`. (A `tool_result` can't mix `search_result` blocks with other blocks, so "nothing found" is plain text.)

**Step by step:**

1. Nothing found: say so in plain text, so the model knows the search ran and came back empty:
   ```python
       if not chunks:
           return NOT_FOUND
   ```
2. One block per chunk. `source` is what the citation will point back to, so use the chunk id: it names the document and the chunk. Each paragraph is its own text block, because the model cites whole text blocks: smaller blocks give more precise citations. Citations are off unless you enable them:
   ```python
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
   ```

### 2. `cited_answer(response) -> Answer`

`response.content` is a list of blocks. Text blocks may carry `citations`: a list (or `None`) of objects with `type == "search_result_location"`, `source` (your chunk id) and `cited_text` (the paragraph or paragraphs quoted). For example:

```
text block 1: "The API reuses an unchanged prefix"
              citations: [source="caching#1", cited_text="The API reuses an unchanged prefix."]
text block 2: ", and a timestamp at the start breaks it"
              citations: [source="caching#2", cited_text="A timestamp changes every call."]
text block 3: "."
              citations: None
```

becomes:

```python
Answer(
    text="The API reuses an unchanged prefix [1], and a timestamp at the start breaks it [2].",
    sources=[
        "[1] caching#1: The API reuses an unchanged prefix.",
        "[2] caching#2: A timestamp changes every call.",
    ],
    grounded=True,
)
```

The rules:
- **Text:** all text blocks joined as they are (no separator). After a block with citations, add `" [n]"` for each passage it cites, in order; a passage cited twice in one block gets one number.
- **Numbers:** a passage is a `(source, cited_text)` pair. The first new passage is 1, the next new one 2, and so on. A passage cited again later reuses its number; another passage from the same source gets a new one.
- **Sources:** one line per passage, `"[n] <source>: <cited text>"`, in the order of n.
- **Grounded:** `True` if at least one passage was cited. With no citations, `text` is the plain answer, `sources` is `[]` and `grounded` is `False`.
- Skip blocks that aren't text, and citations whose `type` isn't `"search_result_location"`.

**Step by step:**

1. Start an empty text and a dict that remembers each passage's number. A dict, because a passage cited again must get the same number:
   ```python
       text = ""
       numbers: dict[tuple[str, str], int] = {}
   ```
2. Go through the answer's blocks and keep only text blocks (a final answer can also have other kinds). Add each block's text as it is: the model already put the spaces and punctuation in:
   ```python
       for block in response.content:
           if block.type != "text":
               continue
           text += block.text
   ```
3. Still **inside the `for block` loop** (8 spaces, under `text += block.text`): every block has its own citations. Collect this block's numbers. `block.citations` is `None` when the block cites nothing, so `or []` turns that into an empty loop. A new passage gets the next number, `len(numbers) + 1`; a known one keeps its number. `added` keeps each number once per block:
   ```python
           added: list[int] = []
           for citation in block.citations or []:
               if citation.type != "search_result_location":
                   continue
               key = (citation.source, citation.cited_text)
               if key not in numbers:
                   numbers[key] = len(numbers) + 1
               if numbers[key] not in added:
                   added.append(numbers[key])
   ```
4. Put the numbers right after the cited text, still inside the `for block` loop (8 spaces):
   ```python
           text += "".join(f" [{n}]" for n in added)
   ```
5. After the loop, list the passages. A dict keeps insertion order, so they come out as 1, 2, 3. No numbers at all means nothing was cited: the answer isn't grounded:
   ```python
       sources = [f"[{n}] {source}: {cited}" for (source, cited), n in numbers.items()]
       return Answer(text=text, sources=sources, grounded=bool(numbers))
   ```

**Run** prints one search result as the model gets it, then asks three questions (one answered by one document, one by two, and one the documents don't cover) and shows each answer with its sources and whether it is grounded. It makes about 6 calls to your model. **Check** replays hand-written responses.
