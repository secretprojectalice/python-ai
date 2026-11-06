"""Run me: a real agent with two tools answers a question that needs several steps."""

import ast
import operator
import os

from anthropic import Anthropic

from agent import AgentError, Tool, run_agent

POPULATION_MILLIONS = {"ukraine": 37.0, "poland": 36.6, "germany": 83.3, "france": 68.4, "spain": 48.6}


def get_population(country: str) -> float:
    print(f"  [tool] get_population({country!r})")
    if country.lower() not in POPULATION_MILLIONS:
        raise KeyError(f"no data for {country!r}; known: {', '.join(POPULATION_MILLIONS)}")
    return POPULATION_MILLIONS[country.lower()]


OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def calculate(expression: str) -> float:
    """Arithmetic only: + - * / and parentheses. Never eval() model input."""
    print(f"  [tool] calculate({expression!r})")

    def ev(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](ev(node.left), ev(node.right))
        raise ValueError(f"unsupported expression: {expression!r}")

    return round(ev(ast.parse(expression, mode="eval").body), 4)


TOOLS = [
    Tool(
        name="get_population",
        description="Population of a country in millions (2024 estimate).",
        input_schema={
            "type": "object",
            "properties": {"country": {"type": "string", "description": "Country name in English"}},
            "required": ["country"],
        },
        fn=get_population,
    ),
    Tool(
        name="calculate",
        description="Evaluate an arithmetic expression with + - * / and parentheses. "
        "Use it for every calculation instead of doing math in your head.",
        input_schema={
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "e.g. (37.0 + 36.6) / 2"}},
            "required": ["expression"],
        },
        fn=calculate,
    ),
]

client = Anthropic()
model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
task = "What is the combined population of Ukraine, Poland and Atlantis, in millions?"
print(f"Task: {task}\n")
try:
    result = run_agent(client, task, TOOLS, model=model, max_turns=6)
    print(f"\nAnswer ({result.turns} model calls, stop: {result.stop_reason}):\n{result.text}")
except AgentError as e:
    print(f"\nAgentError: {e}")
