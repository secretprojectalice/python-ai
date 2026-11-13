"""Run me: a short research session with your v2 assistant: search, read, cite, take notes."""

import os

from anthropic import Anthropic

from assistant import AgentError, BudgetExceededError, ResearchAssistant
from hooks import make_approve_writes, redact_secrets
from research import research_tools
from sources import make_source
from tools import Notebook
from trim import make_trim_result

source = make_source()
if source.name == "tavily":
    print("Search source: tavily (the web, through the platform proxy)\n")
else:
    print("Search source: corpus (no Tavily key: the bundled articles in /corpus)\n")

notebook = Notebook()
tools = research_tools(source) + notebook.tools()


def approve(question: str) -> bool:
    """No human in the sandbox: a fixed policy approves notes and nothing else."""
    answer = question.startswith("Allow save_note ")
    print(f"  [ask] {question} -> {'approved' if answer else 'denied'}")
    return answer


assistant = ResearchAssistant(
    Anthropic(),
    model=os.environ.get("AGENT_MODEL", "claude-haiku-5-5"),
    tools=tools,
    budget_usd=0.10,
    before=[make_approve_writes({t.name: t for t in tools})],
    after=[redact_secrets, make_trim_result(1500)],
    approve=approve,
)

QUESTIONS = [
    "How does prompt caching lower the cost of an agent? Save a note with the key point.",
    "What breaks the cache?",
]

for question in QUESTIONS:
    print(f"You: {question}")
    try:
        reply = assistant.ask(question)
        calls = f"{reply.turns} model call" + ("" if reply.turns == 1 else "s")
        print(f"Assistant ({calls}): {reply.text}")
        print(f"  Sources, read and cited: {', '.join(reply.sources) or '-'}")
        print(f"  Cited but never read:    {', '.join(reply.unverified) or '-'}\n")
    except (AgentError, BudgetExceededError) as e:
        print(f"!! {type(e).__name__}: {e}\n")

print(f"Notebook: {len(notebook.notes)} note(s): {', '.join(notebook.notes) or '-'}")
print(f"Session: ${assistant.cost_usd:.4f} of the ${assistant.budget_usd:.2f} budget.")
