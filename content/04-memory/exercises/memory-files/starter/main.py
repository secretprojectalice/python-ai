"""Run me twice: the first session tells the agent about you, the second one uses it."""

import os
import shutil
from pathlib import Path

from anthropic import Anthropic

from agent import run_agent
from memory import EMPTY_INDEX, memory_index

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
root = Path("memory")  # in your workspace: it's still there on the next Run
START_OVER = False  # set to True for one Run to delete the memory folder first

if START_OVER and root.exists():
    shutil.rmtree(root)
    print("Deleted the memory folder: this session starts with no memory.\n")

if memory_index(root) == EMPTY_INDEX:
    task = (
        "Please remember for future sessions: I'm a Python developer learning to build "
        "agents, and I prefer short answers with one small code example."
    )
else:
    task = "How should an agent store what it learns about a user between sessions?"

print(f"Memory at the start:\n{memory_index(root)}\n")
print(f"You: {task}\n")
print(f"Assistant: {run_agent(client, model, task, root)}\n")
print(f"Memory at the end:\n{memory_index(root)}")
print("\n(Run again to start a new session with this memory.")
print(" To start over, set START_OVER = True in main.py for one Run.)")
