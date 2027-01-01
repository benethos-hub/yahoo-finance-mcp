"""Serving the tools over stdio, the transport a local client starts itself."""

from __future__ import annotations

import os
import signal
from typing import TYPE_CHECKING

from .. import __version__
from ..logbook import lifecycle
from ..settings import TOKEN_VAR

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from types import FrameType

    from mcp.server.mcpserver import MCPServer

    from ..settings import Settings


def run_stdio(server: MCPServer, settings: Settings) -> None:
    """Say what is starting and serve on stdin and stdout until the client
    closes the pipe or somebody presses Ctrl+C."""
    lifecycle.starting_stdio(__version__)
    if settings.bearer_token is not None:
        lifecycle.token_ignored_under_stdio(TOKEN_VAR)
    previous = signal.getsignal(signal.SIGINT)
    # Left alone when something else decided on it: a shell starts a job in the
    # background with the interrupt ignored.
    if previous is signal.default_int_handler:
        signal.signal(signal.SIGINT, _interrupted)
    try:
        server.run(transport="stdio")
    finally:
        if previous is signal.default_int_handler:
            signal.signal(signal.SIGINT, previous)


def _interrupted(signum: int, frame: FrameType | None) -> None:
    """End the process at once, the way SIGTERM does.

    The SDK reads stdin in a thread, and that read cannot be cancelled. An
    interrupt raised as an exception waits for it, so the server ran on until
    the client sent another line or closed the pipe.
    """
    try:
        lifecycle.interrupted()
    finally:
        # 128 plus SIGINT, as in cli.main. Without the cleanup of the
        # interpreter, which would wait for the same read.
        os._exit(130)
