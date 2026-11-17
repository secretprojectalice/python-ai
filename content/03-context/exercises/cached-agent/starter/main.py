"""Run me: two questions to the research agent, with each call's cache use and cost."""

import os
from pathlib import Path

from anthropic import Anthropic

from agent import PRICES, Result, run_agent
from research import research_tools
from sources import CorpusSource

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
tools = research_tools(CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus"))))


def cost_without_cache(result: Result) -> float:
    """The same tokens, all at the full input price: what the session would cost uncached."""
    input_price, output_price, _ = PRICES[model]
    tokens_in = sum(c.uncached + c.cache_write + c.cache_read for c in result.calls)
    tokens_out = sum(c.output for c in result.calls)
    return (tokens_in * input_price + tokens_out * output_price) / 1_000_000


# Two separate sessions, a few seconds apart: they share the tools and the system prompt.
for question in [
    "How does prompt caching lower the cost of an agent?",
    "What breaks the prompt cache?",
]:
    print(f"Q: {question}")
    result = run_agent(client, model, question, tools)
    print(f"A: {result.text}\n")
    print("          uncached  written     read   output        cost")
    for i, c in enumerate(result.calls, 1):
        print(
            f"  call {i}: {c.uncached:8,} {c.cache_write:8,} {c.cache_read:8,} {c.output:8,}"
            f"  ${c.cost_usd:.6f}"
        )
    print(f"  total ${result.cost_usd:.6f}, without caching ${cost_without_cache(result):.6f}\n")
