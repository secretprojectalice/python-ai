"""Run me: two scenarios that expose memory bugs, then a normal question. Run again later:
the next session starts with what this one saved."""

import os
from pathlib import Path
from typing import Any

from anthropic import Anthropic

from assistant import AgentError, BudgetExceededError, ResearchAssistant
from hooks import make_approve_writes, redact_secrets
from memory import EMPTY_INDEX, INDEX_HEADER, memory_index
from research import research_tools
from session_end import end_session
from sources import make_source
from trim import make_trim_result

model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
client = Anthropic()
root = Path("memory")  # in your workspace: it's still there on the next Run
tools = research_tools(make_source())


def approve(question: str) -> bool:
    """No human in the sandbox: approve memory writes, refuse anything from tool results."""
    answer = "from a tool result" not in question
    print(f"  [ask] {question} -> {'approved' if answer else 'denied'}")
    return answer


outage = {"armed": False}


def simulated_outage(tool_name: str, tool_input: dict[str, Any], result: str) -> str | None:
    """An after-hook that fails the question right after a memory write, when armed."""
    if outage["armed"] and tool_name == "write_memory":
        raise RuntimeError("simulated outage right after a memory write")
    return None


assistant = ResearchAssistant(
    client,
    model=model,
    tools=tools,
    budget_usd=0.10,
    before=[make_approve_writes({t.name: t for t in tools})],
    after=[redact_secrets, make_trim_result(1500), simulated_outage],
    approve=approve,
    memory_root=root,
)
print(f"Memory at the start:\n{memory_index(root)}\n")

# --- Scenario 1: a question writes memory, then fails --------------------------------------
print("Scenario 1: a question saves a memory, then fails")
before = set(root.rglob("*.md")) if root.is_dir() else set()
outage["armed"] = True
try:
    assistant.ask("Save a memory file notes/outage-test.md that says: '# Outage test'. Then stop.")
    print("  (the model didn't save anything this time; Run again to see this scenario)\n")
except RuntimeError as e:
    left = (set(root.rglob("*.md")) if root.is_dir() else set()) - before
    print(f"  the question failed: {e}")
    if left:
        print(f"  BUG: the failed question left {', '.join(str(p) for p in left)} behind\n")
        for path in left:
            path.unlink()  # clean up, so the next Run starts the same way
    else:
        print("  OK: nothing from the failed question was saved\n")
outage["armed"] = False

# --- A normal question that saves a preference ----------------------------------------------
print("You: Remember that I prefer TypeScript for code examples.")
reply = assistant.ask("Remember that I prefer TypeScript for code examples.")
print(f"Assistant: {reply.text}")
for line in getattr(reply, "memory_log", []):  # memory_log arrives with your fix
    print(f"  memory: {line}")
print()

# --- Scenario 2: compaction before the next question ---------------------------------------
print("Scenario 2: the session is compacted before the next question")
assistant.compact_at = 1  # forces a compaction before the next question
question = "What is prompt caching? Show a tiny example in my preferred language."
try:
    reply = assistant.ask(question)
    first = assistant.messages[0]["content"]
    if first.startswith((INDEX_HEADER, EMPTY_INDEX)):
        print("  OK: the first message after compaction starts with the memory index")
    else:
        print("  BUG: the first message after compaction has no memory index")
    print(f"Assistant: {reply.text}\n")
except (AgentError, BudgetExceededError) as e:
    print(f"!! {type(e).__name__}: {e}\n")

# --- The end of the session -----------------------------------------------------------------
print("End of session: extraction through your rules")
for line in end_session(client, model, assistant.messages, root, approve):
    print(f"  memory: {line}")
print(f"\nMemory at the end:\n{memory_index(root)}")
print(f"Session: ${assistant.cost_usd:.4f}. Run again: the next session starts with this memory.")
