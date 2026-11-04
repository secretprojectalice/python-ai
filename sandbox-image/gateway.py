"""LLM gateway: the only thing sandboxes can reach.

Runs in its own container attached to two networks: the internal sandbox network (no internet)
and the default bridge. It relays raw TCP from :8080 to exactly one target: the backend's LLM
proxy port on the host (GATEWAY_TARGET, e.g. host.containers.internal:8001). It cannot be
pointed anywhere else by the sandbox, and the platform API port is never reachable through it.
"""

import asyncio
import os

LISTEN_PORT = 8080
TARGET_HOST, TARGET_PORT = os.environ["GATEWAY_TARGET"].rsplit(":", 1)


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (ConnectionError, OSError):
        pass
    finally:
        writer.close()


async def handle(client_r: asyncio.StreamReader, client_w: asyncio.StreamWriter) -> None:
    try:
        upstream_r, upstream_w = await asyncio.open_connection(TARGET_HOST, int(TARGET_PORT))
    except OSError:
        client_w.close()
        return
    await asyncio.gather(pipe(client_r, upstream_w), pipe(upstream_r, client_w))


async def main() -> None:
    server = await asyncio.start_server(handle, "0.0.0.0", LISTEN_PORT)
    print(f"gateway :{LISTEN_PORT} -> {TARGET_HOST}:{TARGET_PORT}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
