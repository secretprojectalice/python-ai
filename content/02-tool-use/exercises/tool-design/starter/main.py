"""Run me: a real agent answers a question with the tools in tools.py.

Run it before and after your rewrite, and compare the tool calls and what the model gets back.
"""

import os

from anthropic import Anthropic

from agent import AgentError, run_agent
from tools import TOOLS

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
task = (
    "Which papers in the library are about agent memory? For the one added most recently, "
    "summarise what it proposes. Mention paper ids."
)
print(f"Task: {task}\n")
try:
    result = run_agent(client, task, TOOLS, model=model)
    print(f"\nAnswer ({result.turns} model calls):\n{result.text}")
except AgentError as e:
    print(f"\nAgentError: {e}")
