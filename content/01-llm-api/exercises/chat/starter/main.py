"""Run me: a short conversation, then the same follow-up question without any history."""

import os

from anthropic import Anthropic

from chat import Chat

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
SYSTEM = (
    "You are a research assistant. Answer in at most two sentences, "
    "because your answers are read in a terminal."
)

chat = Chat(client, model=model, system=SYSTEM)
for question in [
    "I'm researching how AI agents remember things. What's the simplest kind of agent memory?",
    "And what's its main limitation?",
    "Remind me: what was my research topic?",
]:
    before = chat.input_tokens
    print(f"You: {question}")
    print(f"Claude: {chat.send(question)}")
    print(f"  [this call sent {chat.input_tokens - before} input tokens]\n")

print(f"Total: {chat.input_tokens} input + {chat.output_tokens} output tokens over 3 turns.\n")

print("--- A new Chat, with no history ---")
fresh = Chat(client, model=model, system=SYSTEM)
print("You: Remind me: what was my research topic?")
print(f"Claude: {fresh.send('Remind me: what was my research topic?')}")
