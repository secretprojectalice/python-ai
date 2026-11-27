"""Ask an easy and a hard question: see which path each takes and which model answers."""

import os
from pathlib import Path

from anthropic import Anthropic
from chunks import chunk_document
from corpus import load_corpus
from route import build_graph

# USD per million input / output tokens (Anthropic first-party prices)
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}
QUESTIONS = [
    "What is prompt caching?",
    "Compare prompt caching and compaction: when does each one help a long agent session?",
]

calls: list[tuple[str, int, int]] = []  # (model, input tokens, output tokens) of every call


class CountingClient(Anthropic):
    """The usual client, recording each call's model and tokens so Run can price them."""

    def __init__(self) -> None:
        super().__init__()
        create = self.messages.create

        def counted(**kwargs):  # type: ignore[no-untyped-def]
            response = create(**kwargs)
            calls.append(
                (kwargs["model"], response.usage.input_tokens, response.usage.output_tokens)
            )
            return response

        self.messages.create = counted  # type: ignore[method-assign]


docs = load_corpus(Path(os.environ.get("CORPUS_DIR", "/corpus")))
chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
graph = build_graph(CountingClient(), chunks)

for question in QUESTIONS:
    calls.clear()
    print(f"\nQ: {question}")
    path, state = [], {}
    for update in graph.stream({"question": question}, stream_mode="updates"):
        for node, changes in update.items():
            path.append(node)
            state.update({k: v for k, v in (changes or {}).items() if k != "found"})
            if node == "split":
                print(f"  split into: {changes['parts']}")
    print(f"  path: {' -> '.join(path)}")
    print(f"  answered by: {state.get('model')}\n")
    print(state.get("answer", "(no answer)"))
    cost = 0.0
    for model, tokens_in, tokens_out in calls:
        price_in, price_out = PRICES[model]
        cost += (tokens_in * price_in + tokens_out * price_out) / 1_000_000
    models = ", ".join(model.removeprefix("claude-") for model, _, _ in calls)
    print(f"\n  {len(calls)} calls ({models}): ${cost:.5f}")
