"""Serving the tools over stdio, the transport a local client starts itself."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .. import __version__
from ..logbook import lifecycle
from ..settings import TOKEN_VAR

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer

    from ..settings import Settings


def run_stdio(server: MCPServer, settings: Settings) -> None:
    """Say what is starting and serve on stdin and stdout until the client
    closes the pipe."""
    lifecycle.starting_stdio(__version__)
    if settings.bearer_token is not None:
        lifecycle.token_ignored_under_stdio(TOKEN_VAR)
    server.run(transport="stdio")
