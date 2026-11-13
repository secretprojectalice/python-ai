"""Run me: measure a recorded research session, call by call, with real token counts."""

import json
import os
from pathlib import Path

from anthropic import Anthropic

from context import CONTEXT_WINDOW, ContextFullError, context_report, ensure_room

client = Anthropic()  # count_tokens is free: this Run costs nothing
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
window = CONTEXT_WINDOW[model]

# A short session from lesson 2.6's assistant: one search, then two documents read.
session = json.loads((Path(__file__).parent / "transcript.json").read_text())
system, tools, messages = session["system"], session["tools"], session["messages"]

print(f"Model: {model}, context window: {window:,} tokens\n")
print("            system   tools  messages   total  window used")
report = None
for end in range(1, len(messages) + 1, 2):  # each model call sends everything up to a user message
    report = context_report(client, model, messages[:end], system=system, tools=tools)
    used = report.total / window
    print(
        f"Call {end // 2 + 1}:  {report.system:8,} {report.tools:7,} {report.messages:9,}"
        f" {report.total:7,}  {used:.3%}"
    )

assert report is not None
print(f"\nTool results and history are now {report.messages / report.total:.0%} of the request.")

small_window, reserve = 2_000, 1_000
print(f"\nThe same request in a pretend {small_window:,}-token window,", end=" ")
print(f"with {reserve:,} kept for the answer:")
try:
    ensure_room(report, small_window, reserve)
    print("  It fits.")
except ContextFullError as e:
    print(f"  ContextFullError: {e}")
