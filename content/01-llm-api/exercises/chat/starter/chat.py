"""A conversation with Claude: your code keeps the history, the model keeps nothing."""

from typing import Any

from anthropic import Anthropic


class Chat:
    def __init__(
        self,
        client: Anthropic,
        *,
        model: str,
        system: str,
        max_tokens: int = 500,
        max_exchanges: int | None = None,
    ) -> None:
        self.client = client
        self.model = model
        self.system = system
        self.max_tokens = max_tokens
        # How many earlier exchanges to send; one exchange = a user message + the reply,
        # so that's 2 * max_exchanges messages. None: send the whole history.
        self.max_exchanges = max_exchanges
        self.messages: list[dict[str, Any]] = []  # the full history, never trimmed
        self.input_tokens = 0
        self.output_tokens = 0

    def send(self, text: str) -> str:
        """Send one user message with the history, record the reply and return its text."""
        # TODO: call the API with the system prompt and the history plus the new user
        #       message (only the last `max_exchanges` exchanges, if set). Only after the
        #       call succeeds, append both messages to self.messages and add up the usage.
        raise NotImplementedError
