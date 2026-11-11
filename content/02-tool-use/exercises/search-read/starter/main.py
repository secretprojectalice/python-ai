"""Run me: a real agent answers a question by searching first, then reading."""

import os

from anthropic import Anthropic

from agent import AgentError, run_agent
from sources import make_source
from tools import make_tools

QUESTION = (
    "How does prompt caching reduce the cost of an agent, and what breaks the cache? "
    "Answer in a short paragraph and list the ids of the documents you read."
)

source = make_source()
if source.name == "tavily":
    print("Search source: tavily (the web, through the platform proxy)\n")
else:
    print("Search source: corpus (no Tavily key: the bundled articles in /corpus)\n")

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
print(f"Question: {QUESTION}\n")
try:
    result = run_agent(client, QUESTION, make_tools(source), model=model, max_turns=8)
    print(f"\nAnswer ({result.turns} model calls):\n{result.text}")
except AgentError as e:
    print(f"\nAgentError: {e}")
