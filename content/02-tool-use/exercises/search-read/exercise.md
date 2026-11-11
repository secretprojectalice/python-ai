---
id: m2-search-read
lesson: m2-search-read
title: Search, then read
timeout_s: 180
uses_search: true
hints:
  - "TavilySource: `response = self.http.post(f\"{self.base_url}/search\", json={...}, headers={\"Authorization\": f\"Bearer {self.api_key}\"})`. If `response.status_code != 200`, raise the ToolError with `error_text(response)`; otherwise `response.json()[\"results\"]`. A small `_post(endpoint, body)` helper serves both methods."
  - "read_document: `doc = source.fetch(doc_id)`, `pages = paginate(doc.text, PAGE_SIZE)`, check `1 <= page <= len(pages)`, then build the three parts: header, `pages[page - 1]`, footer."
---
Give the model two tools: `search` returns short snippets with ids, and `read_document` returns one page of a document. The model decides what is worth reading in full.

Search uses Tavily when your profile has a Tavily key, and the bundled corpus otherwise. Given in `sources.py`: `Hit`, `Document`, `CorpusSource` and `error_text`. In `tools.py`: `paginate`, which splits a text into pages on paragraph boundaries, and `make_tools`, which turns your functions into tools. Edit **`sources.py`** and **`tools.py`**.

### `sources.py`

**`TavilySource.search(query, limit) -> list[Hit]`**: `POST {base_url}/search` with the header `Authorization: Bearer {api_key}` and this JSON body:

```python
{"query": "prompt caching", "max_results": 3}
```

Tavily answers with a list of `results`, each with `title`, `url`, `content` (a snippet) and `score`. Return one `Hit(id=url, title=title, snippet=content)` per result, in order, and remember each URL's title in `self.titles`.

**`TavilySource.fetch(doc_id) -> Document`**: `POST {base_url}/extract`, with the same header, and the body `{"urls": doc_id}`, where `doc_id` is a URL. Tavily answers:

```python
{"results": [{"url": "https://...", "raw_content": "The page as text..."}],
 "failed_results": [{"url": "https://...", "error": "Failed to fetch url"}]}
```

Return `Document(id=doc_id, title=..., text=raw_content)` of the first result. The title is the one remembered from search, or the URL itself if there is none. If `results` is empty, raise `ToolError(f"Could not read {doc_id}: {error}. Try another result.")`, where `error` is the first failed result's `error`. Tavily can do this even with status 200.

For both methods, if the status isn't `200`, raise `ToolError(f"Tavily {endpoint} failed ({status}): {error_text(response)}")`, where `endpoint` is `search` or `extract`. For example: `Tavily search failed (401): Unauthorized: missing API key.`

**`make_source(http=None)`** picks the source from three **environment variables**. You don't set them: in Run, the platform sets `TAVILY_BASE_URL` (the proxy's address) and `TAVILY_API_KEY` (a token for this run) only when your profile has a Tavily key, and always sets `CORPUS_DIR=/corpus`. In Check, the tests set them. Read them with `os.environ.get(...)`, which gives `None` for a variable that isn't set:

- If **both** Tavily variables are set, return `TavilySource(<TAVILY_BASE_URL>, <TAVILY_API_KEY>, http)`.
- Otherwise, return `CorpusSource(Path(<CORPUS_DIR>))`, with `"/corpus"` when `CORPUS_DIR` isn't set.

### `tools.py`

**`paginate(text, page_size) -> list[str]`** is given. It returns the pages as a list of strings, each at most `page_size` characters, cut between paragraphs:

```python
paginate("Aaaa aaaa.\n\nBbbb.\n\n" + "C" * 25, 20)
# ["Aaaa aaaa.\n\nBbbb.", "C" * 20, "C" * 5]
```

**`search(source, query) -> str`**: ask the source for `SEARCH_LIMIT` (5) hits. The first line names the source, then two lines per hit:

```
Source: corpus
1. [prompt-caching] Prompt caching
   ...snippet...
2. [cost-control] Controlling agent costs
   ...snippet...
```

With no hits, the second line is `No results for 'zebra'. Try other words.`

**`read_document(source, doc_id, page=1) -> str`**: fetch the document and split its text with `paginate(doc.text, PAGE_SIZE)` (1000 characters per page). Return a header line, a blank line, the page, a blank line and a footer:

```
# Prompt caching (page 1 of 3)

<the page's text>

[Call read_document with page=2 for more.]
```

On the last page, the footer is `[End of document.]`. A page outside 1 to the number of pages raises `ToolError(f"No page {page}: pages run from 1 to {n}.")`, for example `No page 4: pages run from 1 to 3.` Errors from `fetch` pass through unchanged.

**Run** prints which source it uses, then a real agent answers a question with your two tools. With a Tavily key it searches the web through the platform proxy; you'll see the calls in the Trace tab. **Check** fakes Tavily and uses the corpus; no model or web calls.
