---
title: Citations and grounding
tags: [rag, citations, trust]
---
An answer that cites its sources can be checked. For research agents especially, citations turn "the model says so" into "this document says so, here".

## What to cite

Cite something the reader can open: a document id and section, a URL, a page number. Each claim in the answer should point to the source that supports it, not just list all sources at the end.

## How to get citations

- **Ask for them in the prompt,** with a fixed format such as `[doc-id]` after each claim, and give each retrieved passage a clear id.
- **Use built-in citation features** where the API offers them: some APIs return citations as structured data that points to exact passages of the documents you supplied.
- **Validate them in code:** check that every cited id is one you actually provided. A citation to a source that was never retrieved is a strong sign of a made-up claim.

## Handling missing evidence

Tell the model what to do when the sources do not answer the question: say so, rather than filling the gap from general knowledge. "The provided documents do not cover pricing" is a better answer than a confident guess.

## Citations in evaluation

Citations make evaluation easier too. An automatic check can confirm that each cited passage exists and, with a second model call, that it actually supports the sentence it is attached to.
