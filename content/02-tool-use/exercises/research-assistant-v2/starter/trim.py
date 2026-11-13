"""An after-hook that keeps tool results from flooding the context."""

from tools import AfterHook


def make_trim_result(max_chars: int) -> AfterHook:
    """An after-hook that cuts results longer than max_chars and says so."""
    # TODO: return a function (tool_name, tool_input, result) -> str | None. See the task for
    # the exact note it adds.
    raise NotImplementedError
