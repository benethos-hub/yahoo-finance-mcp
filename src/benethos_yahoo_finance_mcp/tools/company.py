"""What a company reports: its profile, statements, dividends, news,
corporate calendar and shares."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

from .. import yahoo
from ._base import Symbol, register_tool

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer


def get_company_info(symbol: Symbol) -> dict[str, Any]:
    """Get a company profile and key statistics for a Yahoo symbol.

    Use it for what a company is and how it is valued. For the price right
    now use `get_quote`, for reported figures `get_financials`, for an ETF's
    or fund's holdings `get_fund_data`. Returns name, sector/industry,
    location, employee count, and valuation metrics (market cap, trailing
    and forward P/E, P/B, beta, 52-week range, dividend yield) plus a
    business summary. For an ISIN, `resolved_symbol` names the ticker it
    stands for. `financialCurrency` is the currency of the statements, which
    can differ from `currency`, the price's.
    """
    return yahoo.get_company_info(symbol)


def get_financials(
    symbol: Symbol,
    statement: Annotated[
        str,
        Field(
            description="Which statement: 'income' (income statement), "
            "'balance' (balance sheet), or 'cashflow' (cash flow)."
        ),
    ] = "income",
    freq: Annotated[
        str,
        Field(
            description="Reporting frequency: 'annual', 'quarterly', or 'ttm' "
            "(trailing twelve months, income and cashflow only)."
        ),
    ] = "annual",
) -> dict[str, Any]:
    """Get a financial statement for a Yahoo symbol.

    Use it for reported line items such as revenue, net income, debt or free
    cash flow. For reported EPS against the estimate use `get_earnings`, for
    forecasts `get_estimates`, for ratios such as P/E `get_company_info`.
    ETFs and funds have no statements, `get_fund_data` covers them. Each row
    is a line item and each column a reporting period, most recent first.
    Figures are in the company's reporting currency, `financialCurrency` of
    `get_company_info`, which can differ from the currency of the price.
    """
    return yahoo.get_financials(symbol, statement=statement, freq=freq)


def get_dividends(symbol: Symbol) -> dict[str, Any]:
    """Get the dividend and stock-split history for a Yahoo symbol.

    Use it for what was paid and when. Each dividend is dated by its ex-date,
    with the amount per share in the instrument's currency, restated for later
    splits, and each split has its ratio. For the next ex-dividend and pay date
    use `get_calendar`, for the current yield `get_company_info`. Returns the
    most recent 250 of each, oldest first. An instrument that never paid
    answers with empty lists, which is no error. Funds and ETFs list their
    distributions here too.
    """
    return yahoo.get_dividends(symbol)


def get_news(
    symbol: Symbol,
    limit: Annotated[
        int,
        Field(
            description="Maximum number of headlines to return.",
            ge=1,
            le=yahoo.NEWS_MAX,
        ),
    ] = 10,
) -> dict[str, Any]:
    """Get recent news headlines for a Yahoo symbol (up to `limit`, 1-50).

    Each article includes title, summary, publisher, publish time, and URL.
    `source` is `ticker` for Yahoo's news on the symbol. When that has none,
    `source` is `search` for the articles Yahoo's search tags with it, which
    have no summary and are rarely found for symbols outside the US.
    Headlines and summaries only, not the article text.
    """
    return yahoo.get_news(symbol, limit=limit)


def get_calendar(symbol: Symbol) -> dict[str, Any]:
    """Get upcoming corporate-calendar events for a Yahoo symbol.

    Returns the next earnings date(s) with analyst estimate ranges and the next
    dividend / ex-dividend dates. For past reports and their surprises use
    `get_earnings`, for dividends already paid `get_dividends`. An ex-dividend
    date in the past is the last one, not the next.
    `Is Earnings Date Estimate` is true while the earnings date is Yahoo's
    estimate.
    `announced` lists what is announced from the day before to about a month
    ahead, a date before today has passed: a `DIVIDEND` by its ex-date,
    without an amount, a `SPLIT` with `ratio` as new:old, a `STOCK_DIVIDEND`
    with `percent`. Mostly empty.
    Equity-only: an ETF, fund or crypto symbol answers with an error that
    says so. A symbol with an announced action but no calendar answers with
    `calendar` empty and the list.
    """
    return yahoo.get_calendar(symbol)


def get_shares(
    symbol: Symbol,
    start: Annotated[
        str | None,
        Field(
            description="Start date 'YYYY-MM-DD'. Without it the series covers "
            "the last 18 months only."
        ),
    ] = None,
    end: Annotated[
        str | None,
        Field(
            description="End date 'YYYY-MM-DD' to bound the series (optional), "
            "after 'start'."
        ),
    ] = None,
    limit: Annotated[
        int,
        Field(
            description="Maximum number of (most recent) data points to return.",
            ge=1,
            le=yahoo.SHARES_MAX,
        ),
    ] = 50,
) -> dict[str, Any]:
    """Get the shares-outstanding history for a Yahoo symbol.

    Each point is a date and the reported shares outstanding. Only the most
    recent `limit` points are returned. Without `start` the series covers
    the last 18 months, so pass one for anything older. Equity-only: an ETF,
    fund, index or crypto symbol answers with an error that says so, and with
    `start` given with one that the range has no rows.
    """
    return yahoo.get_shares(symbol, start=start, end=end, limit=limit)


def register(server: MCPServer) -> None:
    """Add this module's tools to ``server``, in listing order."""
    for tool, title in (
        (get_company_info, "Company profile"),
        (get_financials, "Financial statements"),
        (get_dividends, "Dividends and splits"),
        (get_news, "News"),
        (get_calendar, "Corporate calendar"),
        (get_shares, "Shares outstanding"),
    ):
        register_tool(server, tool, title)
