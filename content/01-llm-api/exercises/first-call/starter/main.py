"""Run me: two real questions to Claude. Watch the Trace panel while it runs."""

import os

from anthropic import Anthropic

from first_call import ask, cost_usd

client = Anthropic()  # reads ANTHROPIC_API_KEY (here: this run's temporary token)
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")  # from your profile

questions = [
    ("What is an AI agent? Answer in two sentences.", 300),
    ("Name the planets of the solar system, with one fact about each.", 60),  # too small
]
for question, max_tokens in questions:
    answer = ask(client, question, model=model, max_tokens=max_tokens)
    print(f"Q: {question}\n\n{answer.text}\n")
    if answer.stop_reason == "max_tokens":
        print(f"!! Cut off: the answer hit max_tokens={max_tokens}.")
    print(
        f"[{answer.model} | stop: {answer.stop_reason} | "
        f"{answer.input_tokens} in, {answer.output_tokens} out | ${cost_usd(answer):.6f}]\n"
    )
    print("-" * 60)
