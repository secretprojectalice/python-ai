"""Run me: print the specs your @tool generated, check some bad inputs, then run a real agent."""

import json
import os

from anthropic import Anthropic

from agent import AgentError, run_agent
from toolkit import ToolError
from tools import TOOLS, list_new_papers, search_papers

print("== What the model sees ==")
for t in TOOLS:
    print(json.dumps(t.spec(), indent=2))

print("\n== Bad inputs, caught before the function runs ==")
for t, args in [
    (search_papers, {"query": "memory", "limit": 50}),
    (search_papers, {"query": "memory", "sort": "newest"}),
    (list_new_papers, {"since": "March 2026"}),
]:
    try:
        t.run(args)
    except ToolError as e:
        print(f"{t.name}({json.dumps(args)})\n  -> {e}")

print("\n== A real agent with these tools ==")
client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
task = "What was added to the library since August 2026, and what does each of those papers propose?"
print(f"Task: {task}\n")
try:
    result = run_agent(client, task, TOOLS, model=model)
    print(f"\nAnswer ({result.turns} model calls):\n{result.text}")
except AgentError as e:
    print(f"\nAgentError: {e}")
