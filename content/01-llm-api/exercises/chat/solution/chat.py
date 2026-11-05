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
        history = self.messages
        if self.max_exchanges == 0:
            history = []
        elif self.max_exchanges is not None:
            history = history[-2 * self.max_exchanges :]  # each exchange: user + assistant
        user = {"role": "user", "content": text}
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.system,
            messages=[*history, user],
        )
        reply = "".join(block.text for block in response.content if block.type == "text")
        self.messages += [user, {"role": "assistant", "content": reply}]
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens
        return reply
