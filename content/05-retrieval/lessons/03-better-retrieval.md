---
id: m5-better-retrieval
title: "Better retrieval: measure, fuse, rerank"
minutes: 15
---
# Better retrieval: measure, fuse, rerank

> **Why this matters for agents:** there are many tricks to improve search. Each costs code, time or money, and none helps every collection. This lesson shows two tricks, and the one habit that tells you whether to keep them: measure.

## 1. Measure first

When an agent answers badly, ask first: did the right passage reach the model at all? If not, fix the search. If it did, the problem is the model's answer.

To check the search, write an **eval set**: questions, each with the document that answers it.

```
("Why does a timestamp break the cache?",    "prompt-caching")
("When should an agent ask a human first?",  "human-in-the-loop")
```

Run each question through the search and look at the top k results, where k is what the agent sees (here 3). The **hit rate** is the share of questions whose document is among them:

```
3 questions, the right document is in the top 3 for 2 of them  ->  hit rate = 2/3
```

Then every change is an experiment: measure before and after, and keep the change only if the number goes up.

## 2. BM25: better keyword search

Lesson 5.1 counted matching words. BM25, the scoring most search engines use, counts smarter:

- **Rare words weigh more.** "timestamp" is in one chunk, so it says a lot; "agent" is everywhere and says little.
- **Repeats add less and less.** The fifth "cache" in a chunk adds much less than the first.
- **Long texts don't win by size.** A long chunk isn't preferred just because it has more words.

BM25 is given in the exercise. It's still keyword search: strong on exact names, weak on paraphrases.

## 3. Hybrid search: merge two rankings

Keyword search finds exact names; vector search finds meaning. Run both and merge the two lists.

You can't add their scores: BM25 gives 7.3, cosine gives 0.71, so BM25 would decide alone. **Reciprocal rank fusion (RRF)** ignores the scores and uses only positions.

**Rank** is a chunk's position in a list: the first result has rank 1, the second rank 2, and so on. Each list gives every chunk in it some points for its rank:

```
points = 1 / (k + rank)
```

**k is a fixed number you choose once, usually 60** (the value from the paper that introduced RRF; `fuse(rankings, k=60)` in the exercise). A chunk that isn't in a list gets 0 points from that list.

What k changes, for one list:

```
rank        1                2                3                10
k = 0       1/1  = 1.00      1/2  = 0.50      1/3  = 0.33      1/10 = 0.10
k = 60      1/61 = 0.0164    1/62 = 0.0161    1/63 = 0.0159    1/70 = 0.0143

k = 0:   first place is worth 10 times the tenth
k = 60:  all places are worth almost the same
```

Without k, a single first place outweighs everything else, so one search decides alone. With k = 60, every position is worth about the same, so what counts is **how many lists** found the chunk; position only breaks ties.

Add up a chunk's points from both lists, then sort, highest first.

```
          rank 1   rank 2   rank 3
BM25:     A        B        C
vector:   C        A        D

chunk   BM25 rank   vector rank   points
A       1           2             1/61 + 1/62 = 0.0325   <- in both lists
C       3           1             1/63 + 1/61 = 0.0323   <- in both lists
B       2           -             1/62        = 0.0161
D       -           3             1/63        = 0.0159
```

Result: A, C, B, D. A and C were found by both searches, so they beat B and D, which only one search found. A beats C because its ranks (1 and 2) are better than C's (3 and 1).

**Why use it:** no tuning, no model call, a few lines of code.

## 4. Reranking

The first search must be fast, because it looks at every chunk. A **reranker** is slower but more accurate, so it looks only at the best candidates:

```
search: top 20  ->  reranker reorders them  ->  keep the top 3
```

Here the reranker is a model call: "here is the question and 20 passages; return their ids, most relevant first". (Dedicated reranking models exist too, such as Cohere Rerank.)

The model may return a bad answer, so the code cleans it up:

```
candidates:  a, b, c, d
model says:  c, x, a, c      (x is unknown, c is repeated, b and d are missing)
cleaned:     c, a, b, d      (drop x and the repeat, add b and d in their old order)
```

If the answer is cut off or isn't valid JSON, return the candidates in their original order. A broken reranker should cost quality, not results.

## 5. Contextual retrieval (theory only)

A chunk like "This setting is ignored when streaming is on" is hard to find: which setting? Anthropic's **contextual retrieval** asks a model to write one sentence of context for each chunk ("From the API client docs, section on timeouts") and adds it to the chunk before indexing.

In Anthropic's tests it cut failed searches by about a third, and by two thirds combined with BM25 and reranking. It costs one model call per chunk, made cheap by prompt caching. The "title > heading" line from lesson 5.1 is the free version of the same idea.

## What Run shows

Run measures five searches on 14 questions. On this small, clean corpus the differences are small: vector search already finds most answers, and hybrid search changes **which** question fails more than how many. That's a real result. These tricks pay off on large, messy collections, and the eval is how you find out if yours is one.

## Key points

- Measure the search on its own: an eval set and the hit rate at k.
- Keep a change only if the number goes up.
- BM25: rare words weigh more, repeats add less, long texts don't win by size.
- RRF merges rankings by position: chunks found by both searches come first.
- Rerank a wide set of candidates; clean up the model's answer and fall back to the original order if it fails.
