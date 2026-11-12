"""Run me: a real agent researches, takes a note and tries to email it, through your hooks."""

import os

from anthropic import Anthropic

from agent import AgentError, run_agent
from hooks import make_approve_writes, redact_secrets
from tools import NOTES, OUTBOX, TOOLS, cap_search_limit, log_call

TASK = (
    "Find the newest paper in the library about memory, read it, save a one-sentence note "
    "about it, and email that note to team@example.com."
)


def approve(question: str) -> bool:
    """There's no human in this sandbox, so a fixed policy answers: notes yes, email no."""
    answer = question.startswith("Allow save_note ")
    print(f"  [ask]    {question} -> {'approved' if answer else 'denied'}")
    return answer


print(f"Task: {TASK}\n")
client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
try:
    result = run_agent(
        client,
        TASK,
        TOOLS,
        model=model,
        before=[cap_search_limit, make_approve_writes(TOOLS)],
        after=[redact_secrets, log_call],
        approve=approve,
    )
    print(f"\nAnswer ({result.turns} model calls):\n{result.text}")
except AgentError as e:
    print(f"\nAgentError: {e}")
print(f"\nNotebook: {NOTES}\nOutbox:   {OUTBOX}")
