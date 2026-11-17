"""Run me: a three-question session with your v3 assistant, with what each question cost."""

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


# Demo-sized limits, so that clearing and compaction happen within three questions.
assistant = ResearchAssistant(
    Anthropic(),
    model=os.environ.get("AGENT_MODEL", "claude-haiku-5-5"),
    tools=tools,
    budget_usd=0.10,
    before=[make_approve_writes({t.name: t for t in tools})],
    after=[redact_secrets, make_trim_result(1500)],
    approve=approve,
    clear_at=3000,
    keep_last=2,
    compact_at=5000,
)

QUESTIONS = [
    "How does prompt caching lower the cost of an agent? Save a note with the key point.",
    "What breaks the cache?",
    "How do agents keep their context small? Compare two ways.",
]

for question in QUESTIONS:
    summary_before = assistant.summary
    print(f"You: {question}")
    try:
        reply = assistant.ask(question)
        if assistant.summary != summary_before:
            print("  [compacted the session before this question]")
        calls = f"{reply.turns} model call" + ("" if reply.turns == 1 else "s")
        print(f"Assistant ({calls}): {reply.text}")
        print(f"  Sources, read and cited: {', '.join(reply.sources) or '-'}")
        print(f"  Cited but never read:    {', '.join(reply.unverified) or '-'}")
        print(
            f"  Context {assistant.last_context:,} tokens, {len(assistant.messages)} messages,"
            f" this question ${reply.cost_usd:.4f}\n"
        )
    except (AgentError, BudgetExceededError) as e:
        print(f"!! {type(e).__name__}: {e}\n")

print(f"Notebook: {len(notebook.notes)} note(s): {', '.join(notebook.notes) or '-'}")
print(f"Session: ${assistant.cost_usd:.4f} of the ${assistant.budget_usd:.2f} budget.")
