"""What analysts say: recommendations, earnings against estimates,
estimates and rating changes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

from .. import yahoo
from ._base import Symbol, register_tool

# One parameter for both tools, so they describe the choice alike.
Methodology = Annotated[
    str | None,
    Field(
        description="EPS basis: 'gaap' (as reported) or 'normalized' (without "
        "one-off items). Omit for the basis Yahoo uses for the symbol, which "
        "differs between companies, so pick one to compare several. Each EPS "
        "row names its basis in `methodology`, which is Yahoo's own label when "
        "omitted and not always right. A basis Yahoo lacks for a symbol comes "
        "back empty or as null values."
    ),
]

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer


def get_recommendations(symbol: Symbol) -> dict[str, Any]:
    """Get analyst recommendation trends and price targets for a Yahoo symbol.

    Returns the buy/hold/sell trend over recent months plus current/high/low/
    mean/median analyst price targets when available. Use it for the
    analysts' view as a whole. For single rating changes by firm use
    `get_upgrades_downgrades`, for EPS and revenue forecasts `get_estimates`.
    In the trend, `period` 0m is the current month and -1m the one before.
    Equity-only: an ETF, fund or crypto symbol answers with an error that
    says so.
    """
    return yahoo.get_recommendations(symbol)


def get_earnings(
    symbol: Symbol,
    limit: Annotated[
        int,
        Field(
            description="Maximum number of earnings rows to return.",
            ge=1,
            le=yahoo.EARNINGS_MAX,
        ),
    ] = 12,
    methodology: Methodology = None,
) -> dict[str, Any]:
    """Get upcoming and historical earnings for a Yahoo symbol.

    Returns the earnings calendar (upcoming and past dates with EPS estimate,
    reported EPS, and surprise %) plus the recent earnings history. Equity-only:
    an ETF, fund or crypto symbol answers with an error that says so.
    `methodology` applies to the history, the calendar has one basis only.
    For the next date together with the dividend dates use `get_calendar`,
    for forecasts `get_estimates`. The surprise in `earnings_dates` is in
    percent, 3.59 for 3.59%, and in `earnings_history` a fraction, 0.0359.
    `earnings_date` is in New York time for every listing.
    """
    return yahoo.get_earnings(symbol, limit=limit, methodology=methodology)


def get_estimates(symbol: Symbol, methodology: Methodology = None) -> dict[str, Any]:
    """Get forward analyst estimates for a Yahoo symbol.

    Returns earnings and revenue estimates, EPS trend and revisions, and growth
    estimates (small tables keyed by period). Equity-only: an ETF, fund or
    crypto symbol answers with an error that says so. `methodology` applies
    to the three EPS tables, revenue and growth have one basis only. For
    reported EPS against the estimate use `get_earnings`, for ratings and
    price targets `get_recommendations`.
    """
    return yahoo.get_estimates(symbol, methodology=methodology)


def get_upgrades_downgrades(
    symbol: Symbol,
    limit: Annotated[
        int,
        Field(
            description="Maximum number of rating changes to return.",
            ge=1,
            le=yahoo.CHANGES_MAX,
        ),
    ] = 50,
) -> dict[str, Any]:
    """Get recent analyst rating changes (upgrades/downgrades) for a Yahoo symbol.

    Each entry is a firm's rating change with the from/to grade and action, most
    recent first. For the count of all ratings and the price targets use
    `get_recommendations`. Equity-only: an ETF, fund or crypto symbol answers
    with an error that says so.
    """
    return yahoo.get_upgrades_downgrades(symbol, limit=limit)


def register(server: MCPServer) -> None:
    """Add this module's tools to ``server``, in listing order."""
    for tool, title in (
        (get_recommendations, "Analyst recommendations"),
        (get_earnings, "Earnings"),
        (get_estimates, "Analyst estimates"),
        (get_upgrades_downgrades, "Rating changes"),
    ):
        register_tool(server, tool, title)
