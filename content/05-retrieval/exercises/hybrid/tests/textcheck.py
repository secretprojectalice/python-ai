"""Compare texts and show both in full, with line numbers and the first difference marked."""

import pytest

MAX_LINES = 25  # longer texts are cut after this many lines


def check_text(actual: str, expected: str) -> None:
    if actual == expected:
        return
    got, want = actual.split("\n"), expected.split("\n")
    line = next(
        (i for i, (a, e) in enumerate(zip(got, want, strict=False)) if a != e),
        min(len(got), len(want)),  # one text is the start of the other
    )
    parts = [
        f"Your text differs from the expected one at line {line + 1}, marked with >.",
        "",
        f"Expected ({_count(want)}):",
        *_numbered(want, line),
        "",
        f"Yours ({_count(got)}):",
        *_numbered(got, line),
    ]
    if line < len(got) and line < len(want):
        a, e = got[line], want[line]
        column = next((i for i, (x, y) in enumerate(zip(a, e, strict=False)) if x != y), None)
        column = min(len(a), len(e)) if column is None else column
        parts += [
            "",
            f"Line {line + 1}, from column {column + 1} (spaces shown inside quotes):",
            f"  expected: {e!r}",
            f"  yours:    {a!r}",
            "            " + " " * len(repr(e[:column])[:-1]) + "^",
        ]
    pytest.fail("\n".join(parts), pytrace=False)


def _count(lines: list[str]) -> str:
    return "1 line" if len(lines) == 1 else f"{len(lines)} lines"


def _numbered(lines: list[str], marked: int) -> list[str]:
    shown = [
        f"{'>' if i == marked else ' '} {i + 1:>3} | {text}"
        for i, text in enumerate(lines[:MAX_LINES])
    ]
    if len(lines) > MAX_LINES:
        shown.append(f"      ... {len(lines) - MAX_LINES} more lines")
    if marked >= len(lines):
        shown.append(f"> {marked + 1:>3} | (no more lines)")
    return shown
