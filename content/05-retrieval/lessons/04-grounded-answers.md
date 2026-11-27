---
id: m5-grounded-answers
title: "Grounded answers: citations from the API"
minutes: 15
---
# Grounded answers: citations from the API

> **Why this matters for agents:** a retrieval agent is only useful if you can check what it says. An answer is **grounded** when every claim points to the passage it came from. The API can produce those pointers for you, exactly, instead of trusting the model to write them.

## 1. The problem with written citations

In Research Assistant v2 (lesson 2.6), the model wrote citations as text, like `[prompt-caching]`, and your code checked that the id was one it had read. That catches invented ids, but not much else:

```
"Caching cuts costs by 90% [prompt-caching]."
```

The id is real, but did that document say 90%? Your code can't tell: the model chose the id and the claim.

## 2. Search results the API can cite

Instead of a string, a tool can return **`search_result` blocks**. Each one has a source, a title and the text, split into text blocks:

```python
{
    "type": "search_result",
    "source": "prompt-caching#2",                  # any id you choose; comes back in citations
    "title": "Prompt caching > Prefix matching",
    "content": [
        {"type": "text", "text": "The cache matches the prompt byte for byte."},
        {"type": "text", "text": "A timestamp at the start changes every call."},
    ],
    "citations": {"enabled": True},                # off by default
}
```

The model then answers in several text blocks, and the API attaches the passage each one is based on:

```
text: "A timestamp at the start breaks the cache"
citations: [source="prompt-caching#2", cited_text="A timestamp at the start changes every call."]
```

`cited_text` is copied from your search result by the API, not written by the model, so it can't be misquoted. (It also isn't billed as output tokens.)

Two things follow from how it works:

- **The model cites whole text blocks.** One block per paragraph gives a precise citation; one block per chunk would always cite the whole chunk.
- **The source is your id.** Use one you can look up again: here the chunk id, which names the document and the chunk.

## 3. Turning citations into an answer

Your code walks the text blocks, keeps the text, and numbers each new passage:

```
blocks:   "A timestamp breaks the cache"   cites prompt-caching#2
          ", so put it at the end"         cites prompt-caching#3
          "."

answer:   A timestamp breaks the cache [1], so put it at the end [2].
          [1] prompt-caching#2: A timestamp at the start changes every call.
          [2] prompt-caching#3: Put the parts that change last.
```

The user sees numbers and can open each passage. You can log the sources, show them as links, or check them in a test.

## 4. When nothing is found

A vector search always returns its top 3, even for a question the documents don't cover ("What is the capital of Australia?"). So "not found" is decided in two places:

- **The tool:** when the search really returns nothing (an empty index, a filter that matches nothing), say so in plain text: `No passages found.`
- **The prompt:** "answer only from the passages; if they don't answer the question, say the documents don't cover it." The model judges whether the passages answer the question.

Then check the result: **an answer without citations isn't grounded.** It's either an honest "not covered", or the model answered from its own knowledge. Show it differently, or don't show it at all.

## 5. Limits

- **A citation proves where a sentence came from, not that the answer is right.** The model can still combine true passages into a wrong conclusion.
- **All or nothing:** in one request, citations must be enabled on every search result or on none.
- **No structured outputs:** citations with `output_config.format` return a 400 error. If you need JSON, you lose the citations; choose per call.
- **One kind per tool result:** a `tool_result` that contains a `search_result` block can contain only `search_result` blocks. That's why "nothing found" is plain text.

## Key points

- Grounded means every claim points to its passage; API citations make the pointer exact.
- Return search results as `search_result` blocks with citations enabled; one text block per paragraph.
- Read `citations` from the answer's text blocks and number the passages for the user.
- The prompt tells the model to say "not covered"; an answer without citations isn't grounded.
- Citations show the source, not the truth. They can't be combined with structured outputs.
