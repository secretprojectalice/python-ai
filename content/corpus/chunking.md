---
title: Chunking documents
tags: [rag, retrieval, chunking]
---
Before documents can be retrieved, they are usually split into chunks: passages small enough to embed and to fit several into a prompt, yet large enough to carry meaning on their own.

## Chunk size

Small chunks, a few sentences long, make retrieval precise but can lose context: a chunk that says "this method fails on long inputs" is useless if the method is named two paragraphs earlier. Large chunks keep context but dilute the embedding and use more of the prompt. A few hundred tokens per chunk is a common starting point; the right value depends on the documents and should be measured.

## Split on structure

Splitting at fixed character counts cuts sentences and tables in half. Better splitters respect the document's structure: headings, paragraphs, list items, code blocks. Markdown and HTML headings make natural boundaries.

## Overlap

Adding a small overlap between neighbouring chunks, such as the last sentence of one chunk repeated at the start of the next, reduces the chance that an answer straddles a boundary and is lost.

## Add context to each chunk

Prefixing each chunk with the document title and section heading, or with a one-sentence summary of where it sits in the document, makes it far easier to retrieve and to understand in isolation. Keep the document id and position with every chunk so answers can cite their source.
