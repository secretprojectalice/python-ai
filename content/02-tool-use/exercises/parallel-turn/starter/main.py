"""Run me: a real agent researches, reads and takes notes; each turn shows its batches."""

import asyncio
import os

from anthropic import AsyncAnthropic

from agent import AgentError, run_agent
from tools import TOOLS

TASK = (
    "Search the library for papers about memory and, separately, about tools. Read the first "
    "paper of each search, then save a one-sentence note on each paper you read. "
    "Finally, list the notes."
)


async def main() -> None:
    client = AsyncAnthropic()
    model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
    print(f"Task: {TASK}\n")
    try:
        result = await run_agent(client, TASK, TOOLS, model=model)
        print(f"\nAnswer ({result.turns} model calls):\n{result.text}")
    except AgentError as e:
        print(f"\nAgentError: {e}")


asyncio.run(main())
