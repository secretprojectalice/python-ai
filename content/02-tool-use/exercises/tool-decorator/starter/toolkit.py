"""Build tool definitions from plain Python functions, and validate inputs before running them."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel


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
        # TODO: validate `args` with self.model. On a pydantic ValidationError, raise ToolError
        # with the message format from the task. Otherwise call self.fn with the validated
        # values and return the result as a string.
        raise NotImplementedError


def tool(fn: Callable[..., Any]) -> Tool:
    # TODO: build a Tool from fn: name, description and argument descriptions from the
    # docstring, a pydantic model from the signature, input_schema from that model (see the task).
    raise NotImplementedError
