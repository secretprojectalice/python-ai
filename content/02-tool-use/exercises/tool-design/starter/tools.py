"""Three badly designed tools. Rewrite them (see the task).

The model sees only each tool's name, description and input_schema, never this code.
"""

import json
from datetime import datetime

from agent import Tool, ToolError  # noqa: F401  (you'll raise ToolError in your rewrite)
from library import PAPERS


# TODO: rewrite as `search_papers`: clear spec, words matched anywhere in title or summary,
# compact one-line results with ids, a helpful message when nothing matches, a `limit`.
def query(q: str) -> str:
    return json.dumps([p for p in PAPERS if q.lower() in str(p["title"]).lower()])


# TODO: rewrite as `get_paper`: look papers up by the ids that search returns (not row
# numbers), readable output, a long summary cut down, an error that says what to do next.
def fetch(id: int) -> str:
    return json.dumps(PAPERS[id])


# TODO: rewrite as `list_new_papers`: say which date format `since` takes (with an example),
# and turn a bad date into an error that shows the format.
def papers_by_date(d: str) -> str:
    day = datetime.strptime(d, "%Y-%m-%d").date().isoformat()
    return json.dumps([p for p in PAPERS if str(p["added"]) >= day])


TOOLS = [
    Tool(
        name="query",
        description="Query.",
        input_schema={"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]},
        fn=query,
    ),
    Tool(
        name="fetch",
        description="Fetch a record.",
        input_schema={"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
        fn=fetch,
    ),
    Tool(
        name="papers_by_date",
        description="Papers by date.",
        input_schema={"type": "object", "properties": {"d": {"type": "string"}}, "required": ["d"]},
        fn=papers_by_date,
    ),
]
