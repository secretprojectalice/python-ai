"""Integration tests against real Docker. Skipped when Docker or the sandbox image is missing.

Build the image first: docker build -t platform-sandbox:dev sandbox-image
"""

import asyncio
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from app.sandbox.base import Exit, Output, RunSpec, SandboxEvent
from app.sandbox.docker import DockerSandbox

IMAGE = "platform-sandbox:dev"


def _sandbox() -> DockerSandbox:
    return DockerSandbox(
        IMAGE,
        network="academy-sandbox",
        gateway_name="academy-llm-gateway-8001",
        gateway_target="host.containers.internal:8001",
    )


def _image_available() -> bool:
    if shutil.which("docker") is None:
        return False
    result = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True)
    return result.returncode == 0


pytestmark = pytest.mark.skipif(not _image_available(), reason="Docker or sandbox image missing")


def _run(spec: RunSpec) -> list[SandboxEvent]:
    async def collect() -> list[SandboxEvent]:
        return [e async for e in _sandbox().run(spec)]

    return asyncio.run(collect())


def _stdout(events: list[SandboxEvent]) -> str:
    return "".join(e.text for e in events if isinstance(e, Output) and e.stream == "stdout")


def test_runs_code_and_streams_output(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print('hello from sandbox')")
    started = time.monotonic()
    events = _run(RunSpec(command=["python", "main.py"], workspace=tmp_path))
    print(f"run latency: {time.monotonic() - started:.2f}s")
    assert _stdout(events) == "hello from sandbox\n"
    assert events[-1] == Exit(code=0)


def test_no_network(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        "import socket\n"
        "try:\n    socket.create_connection(('1.1.1.1', 80), timeout=2); print('online')\n"
        "except OSError:\n    print('offline')\n"
    )
    assert _stdout(_run(RunSpec(command=["python", "main.py"], workspace=tmp_path))) == "offline\n"


def test_runs_as_non_root_with_readonly_root_fs(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        "import os\nprint(os.getuid())\n"
        "try:\n    open('/etc/x', 'w'); print('writable')\nexcept OSError:\n    print('readonly')\n"
    )
    out = _stdout(_run(RunSpec(command=["python", "main.py"], workspace=tmp_path)))
    assert out == "10001\nreadonly\n"


def test_timeout_kills_run(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("import time\ntime.sleep(60)")
    events = _run(RunSpec(command=["python", "main.py"], workspace=tmp_path, timeout_s=3))
    assert events[-1] == Exit(code=None, timed_out=True)


@pytest.mark.parametrize(("code", "expected"), [('print("hi")', False), ('print("hello")', True)])
def test_check_mode_end_to_end(tmp_path: Path, code: str, expected: bool) -> None:
    from app.content import load_course
    from app.runs import build_spec, parse_junit
    from app.schemas import RunMode
    from tests.conftest import FIXTURE_CONTENT

    exercise = load_course(FIXTURE_CONTENT).exercise("m0-hello")
    assert exercise is not None
    workspace, out = tmp_path / "ws", tmp_path / "out"
    workspace.mkdir()
    out.mkdir()
    (workspace / "main.py").write_text(code)

    _run(build_spec(RunMode.check, exercise, workspace, out))
    results = parse_junit(out / "junit.xml")
    assert [r.passed for r in results] == [expected]


def test_cleanup_removes_gateway_and_network() -> None:
    from app.sandbox.cleanup import cleanup

    name, network = "academy-llm-gateway-cleanup-test", "academy-sandbox-cleanup-test"
    sandbox = DockerSandbox(
        IMAGE, network=network, gateway_name=name, gateway_target="host.containers.internal:1"
    )
    asyncio.run(sandbox.prepare())
    # Scoped to this test's names: a running dev gateway must stay untouched.
    removed = asyncio.run(cleanup(prefixes=(name,), network=network))
    assert removed == [f"container {name}", f"network {network}"]
    names = subprocess.run(
        ["docker", "ps", "-a", "--format", "{{.Names}}"], capture_output=True, text=True
    ).stdout.split()
    assert name not in names


def test_missing_mount_source_is_refused_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    spec = RunSpec(command=["true"], workspace=tmp_path, extra_dirs={"/check/tests": missing})
    with pytest.raises(FileNotFoundError):
        _run(spec)
    assert not missing.exists()


def test_corpus_is_readable_but_read_only(tmp_path: Path) -> None:
    from app.content import load_course
    from app.runs import build_spec
    from app.schemas import RunMode
    from tests.conftest import FIXTURE_CONTENT

    course = load_course(FIXTURE_CONTENT)
    exercise = course.exercise("m0-hello")
    assert exercise is not None
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "main.py").write_text(
        "import os, pathlib\n"
        "root = pathlib.Path(os.environ['CORPUS_DIR'])\n"
        "print(sorted(p.name for p in root.iterdir()))\n"
        "try:\n"
        "    (root / 'new.md').write_text('x')\n"
        "except OSError:\n"
        "    print('read-only')\n"
    )
    spec = build_spec(
        RunMode.run, exercise, workspace, tmp_path / "out", corpus_dir=course.corpus_dir
    )
    events = _run(spec)
    out = "".join(e.text for e in events if isinstance(e, Output))
    assert "['agent-loop.md', 'tool-design.md']" in out
    assert "read-only" in out
