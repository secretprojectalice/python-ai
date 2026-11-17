---
id: m3-prompt-caching
title: Prompt caching
minutes: 20
---
# Prompt caching

> **Why this matters for agents:** an agent sends almost the same request again and again: the same tools, the same system prompt, the same history, plus a little more each step. Without caching you pay full price for all of it on every call. With caching, the repeated part costs a tenth, and the agent answers faster. It takes three small changes to the code, and one silent mistake undoes it all.

## The problem: the same start, again and again

Look at the session you measured in lesson 3.1, call by call:

```
call 1: [tools][system][question]
call 2: [tools][system][question][search][result]
call 3: [tools][system][question][search][result][read][page]
        \______________ sent before ______________/ new
```

Each call repeats everything the previous call sent and adds a little at the end. By call 3, most of the request is something the API has already seen.

## What the cache keeps

Before the model can write a word, it has to process the whole prompt, token by token. That processing is what you pay for as input tokens.

**Prompt caching** keeps the processed state of a prompt's **beginning** on Anthropic's servers for a few minutes. When a later request starts with exactly the same content, the API reuses that work instead of doing it again:

- **Cheaper:** reading from the cache costs about 10% of the normal input price.
- **Faster:** less to process before the first word comes back.
- **Same answers:** the model sees exactly the same prompt either way; only the work of reading it is reused.

A cache entry belongs to your organization (on the Claude API, to your workspace). It's never shared with anyone else.

## A prefix match, in a fixed order

The API always assembles a request in this order, whatever order you pass the arguments in:

```
tools  ->  system  ->  messages (oldest first)
```

The cache can only reuse a request's **beginning**, and only if it's **identical**, byte for byte, from the very first token. If one character differs at some point, everything before it can still be reused, and everything after it has to be processed again, even if the rest is identical.

That's why order matters. A timestamp at the end of the system prompt changes the request at that point on every call. The tools before it could still be reused, but the system prompt and the whole conversation after it can't.

## Breakpoints: you choose where to cache

Nothing is cached unless you ask. You ask by putting a **breakpoint** on a block: `"cache_control": {"type": "ephemeral"}`. It means: *cache everything from the start of the request up to and including this block.* ("Ephemeral" is the only type: the entry is kept for a limited time.)

The system prompt can be a plain string or a list of text blocks; to carry a breakpoint, it must be a list:

```python
response = client.messages.create(
    model=model,
    max_tokens=1024,
    tools=tools,
    system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
    messages=messages,
)
```

Tools come before the system prompt, so this one breakpoint caches the tools **and** the system prompt together.

A breakpoint can go on a tool definition, a system text block, or a block inside a message (text, `tool_use`, `tool_result` and others). A request can have at most **4**.

**A cache entry is a snapshot of the whole request up to one position.** The API can't take a snapshot apart and reuse only its first part. At a breakpoint, on every request, it:

1. looks for a snapshot ending **exactly here**, with exactly this content before it;
2. if there's none, walks back block by block, **up to 20 positions**, looking for a snapshot an earlier request left (a run of `tool_use` blocks counts as one position, and so does a run of `tool_result` blocks), and reads the first it finds;
3. processes the rest and **writes** a new snapshot here. You pay the write price only for the part that wasn't read.

Example: one breakpoint on the last block, two calls of one session.

```
call A:  [tools][system][1][2][3][4][5][6]       breakpoint on 6
         nothing cached: process everything, write snapshot S6

call B:  [tools][system][1][2][3][4][5][6][7]    breakpoint on 7
         S7? no. Walk back: 6? yes, S6: read tools..6, process 7, write S7
```

Two things people often get wrong about this search:

- **It's done by the API, not the model.** Anthropic's servers look up the cache before the model processes anything; the model never knows a cache exists.
- **20 is how far it searches, not how much it reads.** Once it finds a snapshot, it reads **everything** up to it:

```
call 50:  [tools][system][1] ... [98][99][100]     breakpoint on 100
          100? no. 99? no. 98? yes: S98 (left by call 49)
          -> read tools + system + blocks 1..98 (maybe 50,000 tokens), process 99 and 100
```

So **reads only land where an earlier request put a breakpoint**, and the breakpoint must **move** with the conversation. Leave it on block 6 and call B still reads S6, but block 7 is never cached; by call D, blocks 7, 8 and 9 are all processed at full price.

## Automatic caching for the conversation

In an agent loop, the end of the conversation moves on every call. You could move a breakpoint to the last block yourself each time, but the API can do it for you. Pass `cache_control` to `messages.create` itself:

```python
response = client.messages.create(
    model=model,
    max_tokens=1024,
    tools=tools,
    system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
    messages=messages,
    cache_control={"type": "ephemeral"},  # automatic: a breakpoint on the last block
)
```

This **automatic caching** puts a breakpoint on the last block of the request and moves it forward as the conversation grows. It counts as one of the 4 breakpoints.

## Why more than one breakpoint

The automatic breakpoint handles one session. It misses in two cases.

**A new session.** It starts with a different question:

```
session 1 wrote:  S6, S7, S8 ...                     (all after the conversation)
session 2, call 1: [tools][system][new question]     breakpoint on the question
                   exact match? no. Walk back: a snapshot right after system? none written
                   -> miss: tools and system prompt paid in full, though identical
```

Add a breakpoint on the system prompt, and every request also writes a snapshot ending right after `system`:

```
session 2, call 1: [tools][system][new question]
                   walk back: snapshot after system? yes: read tools + system, process the question
```

**A long turn.** One step adds more than 20 positions, for example text, a tool call and its result, repeated:

```
call A:  [...][6]                                         snapshot S6
call B:  [...][6][7][8] ... [29]                          breakpoint on 29
         walk back 20 positions: 28, 27 ... 9. S6 is 23 back: never reached -> miss
```

A breakpoint in the middle of the turn, around block 18, bridges the gap. Each breakpoint searches on its own, so the one on the system prompt still matches: even in this miss, the tools and system prompt are read from the cache, and only the conversation is paid in full.

In a normal agent loop each call adds 2 positions (the model's turn and the tool results), far below 20.

**Why at most 4?** That's the API's limit; you rarely need more than 2 or 3:

| # | Where | Read by |
|---|---|---|
| 1 | End of the system prompt | Every session: tools + system prompt |
| 2 | Optional: after a large fixed block at a session's start (a long document every question is about) | Every question about that document |
| 3 | Automatic, on the last block | The next call of this session |
| 4 | Spare: the middle of a turn longer than 20 positions | The next call, when the turn was long |

## One session, call by call

Here is what a healthy session looks like in `usage` (the numbers are from this lesson's exercise, rounded for reading):

| Call | Uncached | Written to cache | Read from cache | Why |
|---|---|---|---|---|
| 1 | 40 | 1,200 | 0 | Nothing cached yet: the tools, the system prompt and the question are written |
| 2 | 30 | 150 | 1,200 | All of call 1 is read; only the new part (the model's search and its result) is written |
| 3 | 20 | 400 | 1,350 | All of call 2 is read; the read document is written |

Three things to notice:

- **Read** grows each call: it's everything the agent has sent before.
- **Written** is small: just what the last step added.
- **Uncached** is a handful of tokens after the last breakpoint.

## What it costs: three kinds of input

`response.usage` splits the input into three fields, priced differently. On Claude Haiku 5.5 (USD per million tokens):

| Field | What it is | Price |
|---|---|---|
| `input_tokens` | Input processed normally: after the last breakpoint, or everything when nothing is cached | $0.10 (the input price) |
| `cache_creation_input_tokens` | Input written to the cache | $0.125 (1.25 x the input price) |
| `cache_read_input_tokens` | Input read from the cache | $0.01 (about 0.1 x the input price) |
| `output_tokens` | The model's answer; caching doesn't change it | $0.50 |

So one call costs, with each field at its own price:

```
cost = ( input_tokens                 x input price            uncached input
       + cache_creation_input_tokens  x input price x 1.25     written to the cache
       + cache_read_input_tokens      x cache read price       read from the cache
       + output_tokens                x output price ) / 1,000,000
```

The **cache read price** is its own price per model, not the input price: about 0.1 x the input price ($0.01 on Haiku 5.5). Example on Haiku 5.5, a call with 20 uncached, 400 written, 1,350 read and 120 output tokens:

```
(20 x 0.10 + 400 x 0.125 + 1,350 x 0.01 + 120 x 0.50) / 1,000,000
= (2 + 50 + 13.5 + 60) / 1,000,000 = $0.0001255
```

Without caching, the same 1,770 input tokens would cost 177 instead of 65.5 (in millionths of a dollar).

**Careful:** `input_tokens` is **not** the size of the prompt any more. It's only the part that wasn't cached. The prompt's size is the sum of the three input fields. An agent that ran for an hour and shows 4,000 `input_tokens` may have sent millions of tokens, almost all of them read from the cache. The cost code from Module 1 counted only `input_tokens`; this lesson's exercise fixes that.

The SDK types the two cache fields as optional (`int | None`), so code must treat a missing value as 0.

**When does it pay off?** A write costs 25% more than normal input; each read saves 90%. Content that's written once and read once costs 1.25 + 0.1 = 1.35 instead of 2 x 1.0: caching already pays off on the second use. Content written and **never** read costs 25% more than no caching at all. That's why you only put breakpoints where the next request will start with the same content.

## The fine print

- **Minimum size:** a breakpoint caches only if everything before it is at least a minimum size: **512 tokens** on Claude Haiku 5.5, Sonnet 5.5 and Opus 5.5 (1,024 to 4,096 on some older models). Below that, nothing is cached and **nothing tells you**: no error, just `cache_creation_input_tokens: 0`. A short system prompt with two small tools may be under the minimum on its own; the conversation behind it gets there quickly.
- **Lifetime:** an entry lives **5 minutes** from the start of the last request that read or wrote it, and every read restarts the clock for free. An agent loop calls every few seconds, so its cache stays warm. For users who come back after 20 minutes there's `{"type": "ephemeral", "ttl": "1h"}`, whose writes cost 2 x the input price.
- **Per model:** an entry is for one model. Switch models mid-session and you start cold.
- **Parallel requests don't share:** an entry can be read only once the response that writes it has started. Requests sent at the same moment (lesson 2.3) each pay full price. Send one, then the rest.

## Silent cache breakers

A cache miss is never an error. Requests keep working; the bill is just higher. These are the usual causes, all of them changes **before** a breakpoint:

| Cause | Why it breaks the cache | Fix |
|---|---|---|
| The time, a request id or a user's name in the system prompt | The system prompt differs on every call or for every user | Put changing details in the messages, after the cached part |
| Adding, removing or reordering tools mid-session | Tools come first: everything after them changes | Keep one fixed tool list per session, in a fixed order |
| Switching models mid-session | Entries are per model | Pick the model per session, not per call |
| Building text in a changing order (a `set`, an unsorted dict, `json.dumps` of data with a changing key order) | Same content, different bytes | Sort before you render |
| Editing earlier messages (shortening an old result, summarizing) | Everything after the edit changes | Do it rarely and in batches (lessons 3.3 and 3.4) |

The exercise's agent has the first one: it writes the current time, down to the second, into the system prompt. The fix moves the time into the first message, read **once** per session. The first message then stays the same for the whole session, so the session's history stays cacheable too. The time is the session's start time, which is what most agents need.

## Check that it works

Read `usage` after every call, not only when you first set caching up. A later change elsewhere, such as a new detail in the system prompt or a tool list built in a different order, can quietly break the cache months later.

A healthy loop looks like the table above:

- `cache_read_input_tokens` grows call by call;
- `cache_creation_input_tokens` is about what the last step added;
- `input_tokens` stays small.

If reads stay at 0 from the second call on, something before the breakpoint changes between calls. Print two consecutive requests and compare them: the first difference is your culprit.

## Key points

- The cache reuses the processed beginning of a request: identical bytes, from the first token, in the order tools, system, messages. Reads cost about 10% of the input price.
- Ask for it with breakpoints: `cache_control` on the last system block (tools + system, for every session) and top-level `cache_control` for automatic caching of the growing conversation.
- `input_tokens` is only the uncached part. Cost = uncached x input price + written x 1.25 x input price + read from the cache x cache read price (about 0.1 x input) + output x output price.
- Below 512 tokens (on the 5.5 models) nothing is cached, silently. Entries live 5 minutes, refreshed by every read.
- Keep everything before a breakpoint fixed: no timestamps or ids in the system prompt, a fixed tool list, one model per session. Check `usage` to know it's working.
