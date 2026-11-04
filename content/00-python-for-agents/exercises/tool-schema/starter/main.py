"""Run me: prints the tool definition, then parses some realistic model outputs."""

import json

from tools import parse_tool_input, search_tool_definition

print("Tool definition sent to the model:")
print(json.dumps(search_tool_definition(), indent=2))

samples = [
    '{"query": "agent memory", "max_results": "3"}',  # number as a string: fine (lax mode)
    '{"query": "MCP auth", "recency_days": 30}',
    '{"max_results": 50}',  # missing query, too many results
    '{"query": ""}',  # empty query
    '{"query": "rag", ',  # broken JSON
]
print("\nParsing model outputs:")
for raw in samples:
    print(f"  {raw:<48} -> {parse_tool_input(raw)!r}")
