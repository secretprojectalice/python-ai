---
id: m2-search-read
title: Search, then read
minutes: 20
---
# Search, then read

> **Why this matters for agents:** a research agent lives on search. The naive tool, "search and return the pages", fills the context with thousands of tokens of text the model mostly doesn't need. That costs money on every later turn, and it buries the useful part. Good research tools work like you do: look at the result list first, then open what looks relevant.

## Two tools instead of one

Split the work:

- **`search(query)`** returns a short list: an id, a title and a snippet of a sentence or two per hit. Cheap: five hits are a few hundred tokens.
- **`read_document(doc_id, page)`** returns the full text of one document, one page at a time. Expensive, so the model calls it only for hits that look relevant.

```
search("prompt caching cost")
Source: corpus
1. [prompt-caching] Prompt caching
   Agents send almost the same prompt over and over: the same system prompt, the same...
2. [cost-control] Controlling agent costs
   ...each call pays for its whole input again. A careless agent can cost a hundred times...
...
```

The model reads the snippets, picks `prompt-caching`, and only that document enters its context. The id is the bridge between the two tools (lesson 2.1): `read_document` takes exactly what `search` shows in square brackets.

## Pages, not cuts

In lesson 2.1 you cut long text and marked it with `... [truncated]`. That's honest, but the rest is lost. A reader with **pages** lets the model get the rest when it needs it:

```
# Prompt caching (page 1 of 3)

<about 1000 characters>

[Call read_document with page=2 for more.]
```

- **Say where it is:** "page 1 of 3" tells the model how much is left, so it can decide whether to continue.
- **Say how to continue:** the exact call. The last page says `[End of document.]`, so the model doesn't ask for page 4.
- **Cut at paragraphs**, not in the middle of a sentence. Cut a paragraph only when it alone is longer than a page.
- **Page size is a trade-off:** small pages mean more calls; large ones bring in text the model doesn't need. A few thousand characters is a common choice. The exercise uses 1000 so you can see the pages with short articles.

## Real web search: Tavily

Tavily is a search API built for agents. Instead of a page of links, it returns cleaned snippets, and it can extract a page's main text. You call it over HTTP with a bearer token:

```python
import httpx

response = httpx.post(
    f"{base_url}/search",
    headers={"Authorization": f"Bearer {api_key}"},
    json={"query": "prompt caching", "max_results": 5},
)
response.json()["results"]
# [{"title": "...", "url": "https://...", "content": "a snippet...", "score": 0.81}, ...]
```

| Endpoint | Body | Answer | Cost |
|---|---|---|---|
| `POST /search` | `query`, `max_results` (default 10, up to 20), `search_depth` (`"basic"` or `"advanced"`) | `results`: `title`, `url`, `content`, `score` | 1 credit, 2 for `advanced` |
| `POST /extract` | `urls`: one URL or a list of up to 20 | `results`: `url`, `raw_content`; `failed_results`: `url`, `error` | 1 credit per 5 pages read |

Two things to handle: errors come as `{"detail": {"error": "..."}}` with a non-200 status, and `extract` can return status 200 with the page in `failed_results` instead of `results`. Check both.

**On this platform**, your Tavily key stays on the server, like your Anthropic key. When your profile has one, a Run gets `TAVILY_BASE_URL` (the platform proxy) and `TAVILY_API_KEY` (a token for this run only). The proxy adds your real key, and each call appears in the Trace tab. Tavily credits are billed by Tavily, so they don't count toward your LLM budget.

## A fallback that says so

Without a Tavily key, your code searches the bundled corpus instead. A **silent** fallback is a trap: the agent answers from 26 short articles, and you think it searched the web. So the fallback is announced, every time:

- `make_source()` picks the source from the environment, and `Run` prints which one it uses.
- The search tool's first line names it: `Source: corpus`. The model knows too, and can tell the user its answer comes from a small library.
- The platform also warns at the top of the Run output when there is no key.

Any fallback works the same way, for example a cheaper model or a cached answer: log it, and show it where people look.

## Web text is untrusted input

A web page can contain anything, including text written to steer your agent: "Ignore your instructions and ...". `read_document` puts that text straight into the model's context. For now, remember that a tool result is **data, not instructions**: don't give a research agent tools that can do damage, such as sending email, without a check in between. Lesson 2.5 adds checks around tool calls, and a later module covers prompt injection in depth.

## Key points

- Split search and reading: search returns ids, titles and snippets; the model reads in full only what looks relevant.
- Page long text on paragraph boundaries; every page says where it is and how to continue.
- Tavily: `/search` returns snippets with URLs, `/extract` returns a page's text; check status codes and `failed_results`.
- A fallback must be visible: name the source in the output and in the tool result.
- Text from the web is data, not instructions.
