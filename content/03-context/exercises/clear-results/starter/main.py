"""Run me: one research question that reads several articles, with the context size per call."""

import os
from pathlib import Path

from anthropic import Anthropic

from agent import CLEAR_AT, KEEP_LAST, run_agent
from research import research_tools
from sources import CorpusSource

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
tools = research_tools(CorpusSource(Path(os.environ.get("CORPUS_DIR", "/corpus"))))

question = (
    "How can an agent keep its context small? Compare prompt caching, large tool results "
    "and short-term memory."
)
print(f"Q: {question}")
print(f"(clearing above {CLEAR_AT:,} tokens, keeping the newest {KEEP_LAST} results)\n")
result = run_agent(client, model, question, tools)
print("          context  cleared results")
for i, c in enumerate(result.calls, 1):
    print(f"  call {i:2}: {c.context:7,}  {c.cleared:3}")
print(f"\nA: {result.text}")
