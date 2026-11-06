---
title: Web search APIs for agents
tags: [search, tools, web]
---
Many agents need fresh information from the web. Web search APIs designed for agents return results in a form a model can use directly, instead of the HTML of a search results page.

## What they return

A typical result has a title, a URL, a short snippet or extracted content, and often a relevance score. Some services can also return the cleaned full text of each page, a short generated answer, or only results from specific domains or a recent time range.

## Wrapping one as a tool

- Expose a small set of inputs: the query, the number of results, and perhaps a time range or domain filter.
- Return compact results, title, URL and snippet, with a stable id or the URL so the model can cite them and ask to read a page in full.
- Put the API key in the tool's code or configuration, never in the model's context.
- Handle errors and rate limits inside the tool, with retries for temporary failures, and return clear error results for the rest.

## Costs and limits

Search APIs are usually billed per request, sometimes with deeper search options costing more, and often with a free monthly allowance. Agents can issue many searches per task, so cap the number of searches per run and cache results for repeated queries.

## Built-in alternatives

Some model APIs offer a search tool that runs on the provider's side: the model searches and reads results without your code doing anything. That is convenient, but you control less of the process, and searches are billed through the model provider.
