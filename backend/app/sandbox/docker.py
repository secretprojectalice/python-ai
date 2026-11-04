"""Docker implementation: one locked-down, short-lived container per run."""

import asyncio
import contextlib
import uuid
from collections.abc import AsyncIterator
from typing import Literal

from app.sandbox.base import Exit, Output, RunSpec, SandboxEvent

CPUS = "1"
MEMORY = "1g"
PIDS_LIMIT = "256"


class DockerSandbox:
    def __init__(self, image: str) -> None:
        self.image = image

    def _docker_args(self, spec: RunSpec, name: str) -> list[str]:
        ws_mode = "rw" if spec.workspace_writable else "ro"
        args = [
            "docker", "run", "--rm", "--init", "--name", name,
            "--user", "10001:10001",
            "--cpus", CPUS, "--memory", MEMORY, "--memory-swap", MEMORY,
            "--pids-limit", PIDS_LIMIT,
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--read-only", "--tmpfs", "/tmp:rw,size=64m",
            "--network", "none",  # 2d: dedicated network that only reaches the LLM proxy
            "--workdir", "/workspace",
            "-v", f"{spec.workspace.resolve()}:/workspace:{ws_mode}",
        ]  # fmt: skip
        for sandbox_path, host_dir in spec.extra_dirs.items():
            args += ["-v", f"{host_dir.resolve()}:{sandbox_path}:ro"]
        if spec.output_dir is not None:
            args += ["-v", f"{spec.output_dir.resolve()}:/out:rw"]
        for key, value in spec.env.items():
            args += ["-e", f"{key}={value}"]
        return [*args, self.image, *spec.command]

    async def run(self, spec: RunSpec) -> AsyncIterator[SandboxEvent]:
        name = f"academy-run-{uuid.uuid4().hex[:12]}"
        proc = await asyncio.create_subprocess_exec(
            *self._docker_args(spec, name),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        queue: asyncio.Queue[Output | None] = asyncio.Queue()

        async def pump(reader: asyncio.StreamReader, stream: Literal["stdout", "stderr"]) -> None:
            while chunk := await reader.read(4096):
                await queue.put(Output(stream, chunk.decode(errors="replace")))
            await queue.put(None)

        assert proc.stdout and proc.stderr
        pumps = [
            asyncio.create_task(pump(proc.stdout, "stdout")),
            asyncio.create_task(pump(proc.stderr, "stderr")),
        ]
        timed_out = False
        try:
            async with asyncio.timeout(spec.timeout_s):
                open_streams = 2
                while open_streams:
                    item = await queue.get()
                    if item is None:
                        open_streams -= 1
                    else:
                        yield item
                await proc.wait()
        except TimeoutError:
            timed_out = True
        finally:
            if proc.returncode is None:
                await _kill(name)
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
            for task in pumps:
                task.cancel()
        yield Exit(code=None if timed_out else proc.returncode, timed_out=timed_out)


async def _kill(name: str) -> None:
    kill = await asyncio.create_subprocess_exec(
        "docker", "kill", name,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )  # fmt: skip
    await kill.wait()
