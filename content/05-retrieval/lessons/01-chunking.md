---
id: m5-chunking
title: Chunking
minutes: 15
---
# Chunking

> **Why this matters for agents:** an agent answers from what retrieval puts in its context. If retrieval returns whole documents, most of what the model reads is beside the point, and the part that matters can get lost. Chunking decides what a search can find at all. No embedding model or reranker later can recover a passage that was cut in the wrong place.

## Why whole documents retrieve badly

In lesson 2.4, `search` scored whole articles and `read_document` returned all of one. That works for 26 short articles. It breaks down as documents grow:

- **The match is diluted.** A question about one detail ("why does a timestamp break the cache?") is about one paragraph. Scored as a whole, a long document mixes that paragraph with everything else it says.
- **The context fills up.** Three whole documents can be thousands of tokens, most of them irrelevant. You pay for them on every turn, and you crowd out the history (Module 3).
- **The answer gets lost.** Models use information at the start and end of a long context more reliably than information in the middle ("lost in the middle"). A precise passage among pages of filler is easy to miss.

**Retrieval-augmented generation (RAG)** therefore works on **chunks**: passages small enough that several fit in a prompt, and large enough to make sense on their own. You split the documents once, ahead of time, and search the chunks.

## Split on structure

The naive splitter cuts every N characters. It slices sentences, tables and code blocks in half, and a chunk that starts mid-sentence matches nothing well.

Better: follow the document's own structure, from coarse to fine.

1. **Sections** (headings): a section is usually about one thing.
2. **Paragraphs** inside a long section, packed together until the next one would make the chunk too big.
3. Only a paragraph that is too big on its own would be split further, at sentences. In this exercise it stays whole.

Libraries offer the same idea: LangChain's `MarkdownHeaderTextSplitter` splits at headings, and `RecursiveCharacterTextSplitter` tries paragraphs, then lines, then words, with `chunk_size` and `chunk_overlap` settings.

## Chunk size is a trade-off

| | Small chunks (a few sentences) | Large chunks (pages) |
|---|---|---|
| Matching | Precise: the chunk is about one thing | Diluted: many topics in one chunk |
| Context | A chunk may not make sense alone ("this method fails on long inputs": which method?) | Self-contained |
| Prompt | Cheap, many fit | Expensive, few fit |

A few hundred tokens is a common starting point. The right size depends on your documents and questions, so measure it: ask real questions and check whether the right chunk comes back. The corpus articles here are tiny (about 250 words), so the exercise uses 80 words.

## Overlap

An answer can straddle a boundary: the setup at the end of one chunk, the conclusion at the start of the next. **Overlap** repeats a little of one chunk at the start of the next, here its last sentence, so either chunk carries the link.

Keep it small and inside a section. A sentence from a different heading adds noise, and every repeated sentence costs tokens twice when both chunks are retrieved. Lesson 5.2 shows the other side: overlapping neighbours look alike, so they tend to fill the top results together.

## Every chunk carries its context

A chunk is read **alone**: by the search, and by the model when it arrives in a tool result. So each chunk keeps where it came from:

```
id:      prompt-caching#2
heading: Prefix matching is exact
text:    Prompt caching > Prefix matching is exact

         The cache matches the beginning of the prompt byte for byte. ...
```

- **The title and heading in the text** help it match ("caching" may appear only in the title) and tell the model what the passage is about. Lesson 5.3 goes further and adds a sentence of context written by a model.
- **The document id and position** let an answer cite its source (lesson 2.6's citations) and let the agent read the neighbouring chunks or the whole document when a passage isn't enough.

## Key points

- Search chunks, not whole documents: the match is sharper, the context smaller, and the answer easier to find.
- Split on structure: sections first, then paragraphs; never mid-sentence.
- Chunk size trades precision against self-containedness. Start around a few hundred tokens and measure.
- Small overlap, inside a section, protects answers that straddle a boundary.
- Every chunk keeps its title, heading, document id and position, so it can be found, understood and cited on its own.
