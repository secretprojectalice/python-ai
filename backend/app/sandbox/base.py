"""Sandbox interface: where learner code runs. Local Docker now; a hosted sandbox can replace it."""

from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol


@dataclass(frozen=True)
class RunSpec:
    command: list[str]
    workspace: Path  # learner files; mounted at /workspace
    workspace_writable: bool = True
    extra_dirs: Mapping[str, Path] = field(default_factory=dict)  # sandbox path -> host dir (ro)
    output_dir: Path | None = None  # host dir mounted rw at /out (e.g. test reports)
    env: Mapping[str, str] = field(default_factory=dict)
    timeout_s: int = 120


@dataclass(frozen=True)
class Output:
    stream: Literal["stdout", "stderr"]
    text: str


@dataclass(frozen=True)
class Exit:
    code: int | None
    timed_out: bool = False


SandboxEvent = Output | Exit


class Sandbox(Protocol):
    def run(self, spec: RunSpec) -> AsyncIterator[SandboxEvent]:
        """Run a command; yield output as it arrives, then exactly one Exit."""
        ...
