"""Draw the chain, run it step by step, then run it with a gate the outline can't pass."""

import os

from anthropic import Anthropic
from chain import build_chain

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
chain = build_chain(client, model)

print("The graph (Mermaid, paste into mermaid.live to see it):")
print(chain.get_graph().draw_mermaid())

print("Run 1: each node's update, as it happens")
for update in chain.stream({"topic": "Prompt caching for agents"}, stream_mode="updates"):
    for node, changes in update.items():
        print(f"\n[{node}] returned {sorted(changes)}")
        for key, value in changes.items():
            print(f"  {key}:\n    " + str(value).replace("\n", "\n    "))

print("\nRun 2: the same topic, but the gate now wants 6 to 8 lines")
strict = build_chain(client, model, min_lines=6, max_lines=8)
state = strict.invoke({"topic": "Prompt caching for agents"})
print("  outline:\n    " + state["outline"].replace("\n", "\n    "))
print(f"  reason: {state.get('reason', '(none)')}")
print(f"  article: {'written' if 'article' in state else 'not written: no call was made for it'}")
