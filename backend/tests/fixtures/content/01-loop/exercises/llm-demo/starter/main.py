import anthropic

# No key or URL here: the platform sets ANTHROPIC_BASE_URL and a short-lived run token.
client = anthropic.Anthropic()

message = client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=300,
    messages=[{"role": "user", "content": "In one sentence: what is an AI agent?"}],
)

# Responses may contain thinking blocks too, so pick the text block.
print(next(block.text for block in message.content if block.type == "text"))
print(f"tokens: {message.usage.input_tokens} in / {message.usage.output_tokens} out")
