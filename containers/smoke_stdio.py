"""List the tools of an image over stdio, for the docker job of CI.

Starts the image the way a directory such as Glama does: over stdio, in a
fresh container without a network, with nothing of ours in its environment.
Sends initialize and tools/list, fails on any line on stdout that is not
JSON-RPC, and compares the tools with the bundle manifest, which
tests/test_mcpb.py holds equal to the registered ones.

Takes the image tag. Run by ``.github/workflows/ci.yml`` from the repository
root. Standard library only.
"""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

MANIFEST = ".github/publish/mcpb/manifest.json"


def smoke(image: str) -> None:
    with open(MANIFEST, encoding="utf-8") as f:
        expected = sorted(tool["name"] for tool in json.load(f)["tools"])

    proc = subprocess.Popen(
        [
            "timeout",
            "60",
            "docker",
            "run",
            "-i",
            "--rm",
            "--network",
            "none",
            image,
            "--transport",
            "stdio",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdin and proc.stdout and proc.stderr

    def send(message: dict[str, Any]) -> None:
        assert proc.stdin
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()

    def answer(wanted: int) -> dict[str, Any]:
        assert proc.stdout and proc.stderr
        for line in proc.stdout:
            message = json.loads(line)  # anything but JSON-RPC on stdout fails here
            if message.get("id") == wanted:
                if "error" in message:
                    sys.exit(f"::error::request {wanted} failed: {message['error']}")
                result: dict[str, Any] = message["result"]
                return result
        proc.kill()
        sys.exit(f"::error::no answer to request {wanted}\n{proc.stderr.read()}")

    send(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "ci-smoke", "version": "0"},
            },
        }
    )
    server = answer(1)["serverInfo"]
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    listing = answer(2)
    proc.stdin.close()
    proc.wait()

    found = sorted(tool["name"] for tool in listing["tools"])
    if "nextCursor" in listing or found != expected:
        sys.exit(
            "::error::tools/list over stdio does not match the bundle manifest\n"
            f"missing: {sorted(set(expected) - set(found))}\n"
            f"extra: {sorted(set(found) - set(expected))}"
        )
    print(
        f"OK: {server['name']} {server['version']} lists {len(found)} tools over stdio"
    )


if __name__ == "__main__":
    smoke(sys.argv[1])
