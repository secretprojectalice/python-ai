from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field

from app.sandbox.base import Exit, Output, RunSpec, SandboxEvent


@dataclass
class FakeSandbox:
    """Scripted sandbox: replays `events`; writes `junit` into /out for check runs."""

    events: list[SandboxEvent] = field(
        default_factory=lambda: [Output("stdout", "hello\n"), Exit(code=0)]
    )
    junit: str | None = None
    error: Exception | None = None
    specs: list[RunSpec] = field(default_factory=list)
    # Simulates learner code doing work while the run is live (e.g. calling the LLM proxy).
    during: Callable[[RunSpec], Awaitable[None]] | None = None

    async def prepare(self) -> None:
        pass

    async def run(self, spec: RunSpec) -> AsyncIterator[SandboxEvent]:
        self.specs.append(spec)
        if self.error:
            raise self.error
        if self.during:
            await self.during(spec)
        if self.junit and spec.output_dir:
            (spec.output_dir / "junit.xml").write_text(self.junit)
        for event in self.events:
            yield event
