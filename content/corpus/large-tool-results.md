---
title: Large tool results
tags: [tools, context, search]
---
A search that returns ten full web pages, or a file reader that returns a 200-page PDF, can fill the model's context in a single turn. Large results are slow, expensive (every later turn pays for them again as input) and make it harder for the model to find what matters.

## Search, then read

The standard pattern splits the work in two. A **search** tool returns short snippets with an id for each hit. A separate **read** tool returns the full text of one document by id. The model scans the snippets, picks the promising ones, and reads only those.

## Paginate

For long documents, the read tool returns one page or chunk at a time and says how many there are: "page 2 of 7". The model can stop reading as soon as it has its answer. Fixed page sizes, measured in characters or tokens, keep each result predictable.

## Trim and say so

If a result has to be cut, cut it at a sensible boundary and add a clear marker such as "[truncated: 12,400 more characters; request page 2]". A silent cut is worse than no cut, because the model will assume it saw everything.

## Return structure, not dumps

Instead of the raw HTML of a page, return its title, URL and main text. Instead of every column of a database row, return the fields the task needs. Shaping results is usually the cheapest improvement you can make to an agent.
