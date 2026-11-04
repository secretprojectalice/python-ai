"""Remove the sandbox infrastructure the backend leaves running on purpose.

The gateway and network survive backend restarts so `--reload` stays fast. Run this to clean up:
    uv run python -m app.sandbox.cleanup
The backend recreates them on its next start.
"""

import asyncio

from app.config import get_settings
from app.sandbox.docker import _docker

PREFIXES = ("academy-llm-gateway-", "academy-run-")


async def cleanup(prefixes: tuple[str, ...] = PREFIXES, network: str | None = None) -> list[str]:
    """Remove gateways, leftover run containers and the sandbox network; return what went."""
    removed: list[str] = []
    code, out = await _docker("ps", "-a", "--format", "{{.Names}}")
    if code != 0:
        raise RuntimeError(f"Docker is not reachable: {out.strip()}")
    for name in out.split():
        if name.startswith(prefixes) and (await _docker("rm", "-f", name))[0] == 0:
            removed.append(f"container {name}")
    network = network or get_settings().sandbox_network
    if (await _docker("network", "rm", network))[0] == 0:
        removed.append(f"network {network}")
    return removed


def main() -> None:
    removed = asyncio.run(cleanup())
    print("\n".join(f"removed {item}" for item in removed) or "nothing to remove")


if __name__ == "__main__":
    main()
