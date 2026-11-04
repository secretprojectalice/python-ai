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
    def __init__(self, image: str, network: str, gateway_name: str, gateway_target: str) -> None:
        self.image = image
        self.network = network
        self.gateway_name = gateway_name
        self.gateway_target = gateway_target  # host:port of the LLM proxy, seen from containers

    async def prepare(self) -> None:
        """Idempotent: internal network + gateway container (sandbox -> gateway -> LLM proxy)."""
        if (await _docker("network", "inspect", self.network))[0] != 0:
            await _check("network", "create", "--internal", self.network)
        code, out = await _docker("inspect", "-f", "{{.State.Running}}", self.gateway_name)
        if code == 0 and out.strip() == "true":
            return
        await _docker("rm", "-f", self.gateway_name)
        await _check(
            "run", "-d", "--rm", "--name", self.gateway_name,
            "--network", "bridge",  # default network: can reach the host
            "--user", "10001:10001", "--cpus", "0.5", "--memory", "128m",
            "--pids-limit", "64", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--read-only",
            "-e", f"GATEWAY_TARGET={self.gateway_target}",
            self.image, "python", "/opt/gateway.py",
        )  # fmt: skip
        await _check("network", "connect", self.network, self.gateway_name)
        await self._wait_for_gateway()

    async def _wait_for_gateway(self, timeout_s: float = 10) -> None:
        """The relay prints a line once it listens; don't report ready before that."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        while loop.time() < deadline:
            _, logs = await _docker("logs", self.gateway_name)
            if "gateway :8080" in logs:
                return
            await asyncio.sleep(0.1)
        raise DockerError(f"{self.gateway_name} did not start listening within {timeout_s}s")

    def _docker_args(self, spec: RunSpec, name: str) -> list[str]:
        ws_mode = "rw" if spec.workspace_writable else "ro"
        args = [
            "docker", "run", "--rm", "--init", "--name", name,
            "--user", "10001:10001",
            "--cpus", CPUS, "--memory", MEMORY, "--memory-swap", MEMORY,
            "--pids-limit", PIDS_LIMIT,
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--read-only", "--tmpfs", "/tmp:rw,size=64m",
            "--network", self.network if spec.network == "llm" else "none",
            "--workdir", "/workspace",
            "-v", f"{spec.workspace.resolve()}:/workspace:{ws_mode}",
        ]  # fmt: skip
        for sandbox_path, host_dir in spec.extra_dirs.items():
            # Docker silently creates a missing host folder (e.g. inside content/): refuse instead.
            if not host_dir.is_dir():
                raise FileNotFoundError(f"Sandbox mount source does not exist: {host_dir}")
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


class DockerError(RuntimeError):
    pass


async def _docker(*args: str) -> tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        "docker", *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    out, _ = await proc.communicate()
    return proc.returncode or 0, out.decode(errors="replace")


async def _check(*args: str) -> str:
    code, out = await _docker(*args)
    if code != 0:
        raise DockerError(f"docker {args[0]} failed: {out.strip()}")
    return out


async def _kill(name: str) -> None:
    kill = await asyncio.create_subprocess_exec(
        "docker", "kill", name,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )  # fmt: skip
    await kill.wait()
