"""Run me: replay a recorded streamed response, slowly, as if it came from the API."""

import time
from collections.abc import Iterator

from stream_parser import parse_sse, text_deltas


def slow_lines(path: str) -> Iterator[str]:
    """Yield the file's lines with a short pause, like a network stream."""
    with open(path) as f:
        for line in f:
            time.sleep(0.05)
            yield line


start = time.perf_counter()
first_text_at = None
for text in text_deltas(parse_sse(slow_lines("response.sse"))):
    if first_text_at is None:
        first_text_at = time.perf_counter() - start
    print(text, end="", flush=True)  # flush: show each piece now

total = time.perf_counter() - start
print(f"\n\nFirst text after {first_text_at:.2f}s, whole stream after {total:.2f}s.")
