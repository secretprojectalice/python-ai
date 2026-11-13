"""An after-hook that keeps tool results from flooding the context."""

from typing import Any

from tools import AfterHook


def make_trim_result(max_chars: int) -> AfterHook:
    """An after-hook that cuts results longer than max_chars and says so."""

    def trim_result(tool_name: str, tool_input: dict[str, Any], result: str) -> str | None:
        if len(result) <= max_chars:
            return None
        return f"{result[:max_chars]}\n[trimmed: showing {max_chars} of {len(result)} characters]"

    return trim_result
