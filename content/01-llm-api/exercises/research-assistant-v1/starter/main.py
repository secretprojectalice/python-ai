"""Run me: a short research session with your assistant, using real calls."""

import os

from anthropic import Anthropic

from assistant import AgentError, BudgetExceededError, ResearchAssistant
from tools import Notebook

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
notebook = Notebook()
assistant = ResearchAssistant(client, model=model, tools=notebook.tools(), budget_usd=0.05)

QUESTIONS = [
    "What are the main kinds of memory an LLM agent can have? Save a note with the key points.",
    "Which of those is the simplest to implement, and why?",
    "What have we noted so far?",
]

for question in QUESTIONS:
    print(f"You: {question}")
    try:
        reply = assistant.ask(question)
        calls = f"{reply.turns} model call" + ("" if reply.turns == 1 else "s")
        print(f"Assistant ({calls}): {reply.text}\n")
    except (AgentError, BudgetExceededError) as e:
        print(f"!! {type(e).__name__}: {e}\n")

print(f"Notebook: {len(notebook.notes)} note(s): {', '.join(notebook.notes) or '-'}")
print(
    f"Session: {assistant.input_tokens} input + {assistant.output_tokens} output tokens, "
    f"${assistant.cost_usd:.4f} of the ${assistant.budget_usd:.2f} budget."
)
