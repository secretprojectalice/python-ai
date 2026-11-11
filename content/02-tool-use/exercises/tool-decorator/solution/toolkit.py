"""Build tool definitions from plain Python functions, and validate inputs before running them."""

import inspect
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model


class ToolError(Exception):
    """A tool failure explained for the model: the message is sent back unchanged."""


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[..., Any]
    model: type[BaseModel]  # validates the input before fn runs

    def spec(self) -> dict[str, Any]:
        """The tool definition for the API, with strict tool use on."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "strict": True,
        }

    def run(self, args: dict[str, Any]) -> str:
        try:
            valid = self.model.model_validate(args)
        except ValidationError as e:
            problems = "; ".join(
                f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}" for err in e.errors()
            )
            raise ToolError(
                f"Invalid input for {self.name}: {problems}. Fix the input and call the tool again."
            ) from None
        return str(self.fn(**valid.model_dump()))


def tool(fn: Callable[..., Any]) -> Tool:
    """Turn a typed, documented function into a Tool."""
    doc = inspect.getdoc(fn)
    if not doc:
        raise TypeError(f"{fn.__name__} needs a docstring: the model reads it as the description")
    description, _, args_section = doc.partition("\nArgs:\n")
    arg_docs = dict(re.findall(r"^\s+(\w+):\s*(.+)$", args_section, re.MULTILINE))

    fields: dict[str, Any] = {}
    for name, param in inspect.signature(fn).parameters.items():
        if param.annotation is inspect.Parameter.empty:
            raise TypeError(f"{fn.__name__}: parameter '{name}' needs a type hint")
        if name not in arg_docs:
            raise TypeError(f"{fn.__name__}: parameter '{name}' has no description under Args:")
        default = ... if param.default is inspect.Parameter.empty else param.default
        fields[name] = (param.annotation, Field(default, description=arg_docs[name]))

    model = create_model(fn.__name__, __config__=ConfigDict(extra="forbid"), **fields)
    return Tool(
        name=fn.__name__,
        description=description.strip(),
        input_schema=_clean(model.model_json_schema()),
        fn=fn,
        model=model,
    )


DROPPED_KEYS = {"title", "minimum", "maximum"}


def _clean(schema: Any) -> Any:
    """Drop pydantic's titles, and the ranges strict tool use rejects (run() still checks them)."""
    if isinstance(schema, dict):
        return {k: _clean(v) for k, v in schema.items() if k not in DROPPED_KEYS}
    if isinstance(schema, list):
        return [_clean(v) for v in schema]
    return schema
