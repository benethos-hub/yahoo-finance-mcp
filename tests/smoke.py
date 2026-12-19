"""Ad-hoc smoke test hitting live Yahoo Finance. Not part of the unit suite.

Exits with 1 when a section came back empty, which a changed library or a changed
Yahoo tends to do without raising anything, and with 3 when Yahoo rate-limits the
run, does not answer in time or serves its outage page, which says nothing about
the versions under test. Any other failure to reach Yahoo, a refused connection or
a broken TLS handshake, can come from a new version and still ends the run with 1.
After a run with a verdict it prints the characters of each tool's answer through
the server, for docs/TOOL-SIZES.md, a measurement that changes no exit code.
``--pause`` waits that many seconds after each call, for a runner that shares its
address with many others.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time

import curl_cffi.requests.exceptions
import requests.exceptions
from mcp.server.mcpserver.exceptions import ToolError as SdkToolError
from yfinance.exceptions import YFDataException

from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.errors import RateLimitError, ToolError

# The exit code of a run that says nothing about the versions, a rate limit,
# a timeout or Yahoo's outage page. The organisation's freshness actions read 3
# as "no verdict".
NO_VERDICT = 3

# The timeouts of yfinance's two HTTP backends. Neither derives from Python's
# own TimeoutError, which a plain socket raises.
TIMEOUTS = (
    TimeoutError,
    curl_cffi.requests.exceptions.Timeout,
    requests.exceptions.Timeout,
)

# What Yahoo's outage page says, the HTML it answers with HTTP 200 while it is
# down. yfinance raises the JSONDecodeError of reading it as data, and the
# exception keeps the page as its ``doc``.
OUTAGE_PAGE = "Will be right back"
# What yfinance raises where it sees that page itself, the market summary
# among other places.
YF_DOWN = "YAHOO! FINANCE IS CURRENTLY DOWN"

# One quote per kind of instrument, since the fields differ by kind: a fund
# has no open, an index no market cap, a London price is in pence.
QUOTE_KINDS = (
    "VOD.L",
    "VWCE.DE",
    "VFIAX",
    "^GSPC",
    "GC=F",
    "EURUSD=X",
    "GBPUSD=X",
    "BTC-USD",
)

_empty: list[str] = []
_pause = 0.0


# One call per tool with its defaults, for the answer sizes in docs/TOOL-SIZES.md,
# and one history of a year beside the default month.
SIZE_CALLS = (
    ("search", {"query": "Microsoft"}),
    ("get_quote", {"symbol": "MSFT"}),
    ("get_quotes", {"symbols": ["MSFT", "AAPL", "SAP.DE", "VWCE.DE", "BTC-USD"]}),
    ("get_history", {"symbol": "MSFT"}),
    ("get_history", {"symbol": "MSFT", "period": "1y"}),
    ("get_company_info", {"symbol": "MSFT"}),
    ("get_financials", {"symbol": "MSFT"}),
    ("get_dividends", {"symbol": "KO"}),
    ("get_news", {"symbol": "MSFT"}),
    ("get_calendar", {"symbol": "MSFT"}),
    ("get_shares", {"symbol": "MSFT"}),
    ("get_recommendations", {"symbol": "MSFT"}),
    ("get_earnings", {"symbol": "MSFT"}),
    ("get_estimates", {"symbol": "MSFT"}),
    ("get_upgrades_downgrades", {"symbol": "MSFT"}),
    ("get_holders", {"symbol": "MSFT"}),
    ("get_insider_activity", {"symbol": "MSFT"}),
    ("get_sec_filings", {"symbol": "MSFT"}),
    ("get_options", {"symbol": "MSFT"}),
    ("get_fund_data", {"symbol": "SPY"}),
    ("get_sector", {"key": "technology"}),
    ("get_industry", {"key": "semiconductors"}),
    ("get_market", {}),
    (
        "screen",
        {
            "filters": [
                {"field": "region", "op": "eq", "value": "us"},
                {"field": "dividend_yield", "op": "btwn", "value": [3, 4]},
            ]
        },
    ),
    ("server_status", {}),
)


def sizes(calls=SIZE_CALLS, server=None):
    """The characters of each answer as the client receives its text block.

    A failed call shows a dash. The section changes no exit code, the sizes
    are a measurement for the docs and no check.
    """
    if server is None:
        from benethos_yahoo_finance_mcp.server import build_server

        server = build_server()
    print("\n=== Answer sizes, characters of the text block ===")
    for tool, arguments in calls:
        try:
            result = asyncio.run(server.call_tool(tool, arguments))
            size = f"{len(result.content[0].text):,}"
        except SdkToolError:
            size = "-"
        print(f"{tool} {json.dumps(arguments)}: {size}")
        if _pause:
            time.sleep(_pause)


def pause_from(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pause", type=float, default=0.0)
    return parser.parse_args(argv).pause


# Fields that are empty on most days and say nothing about Yahoo when they are.
# get_calendar's `announced` lists what is announced for about the coming month,
# and for most symbols nothing is (87 of 119 measured on 2026-12-19).
EMPTY_BY_DAY = ("announced",)


def empty_fields(value):
    """What holds no data: "" for a whole section, else its empty list or dict fields.

    A null stays allowed. Yahoo leaves single figures out, and which ones differs
    by symbol and by day. A field of ``EMPTY_BY_DAY`` may be empty.
    """
    if not value:
        return [""]
    if not isinstance(value, dict):
        return []
    return [
        k
        for k, v in value.items()
        if isinstance(v, (list, dict)) and not v and k not in EMPTY_BY_DAY
    ]


def show(title, value):
    print(f"\n=== {title} ===")
    print(json.dumps(value, indent=2, ensure_ascii=False)[:1500])
    _empty.extend(f"{title}: {field or 'everything'}" for field in empty_fields(value))
    if _pause:
        time.sleep(_pause)


def run():
    """Every tool that asks Yahoo, one section per call."""
    show("search('Apple')", yahoo.search("Apple", limit=3))
    show("search('US0378331005')  # AAPL ISIN", yahoo.search("US0378331005", limit=3))
    show("get_quote('AAPL')", yahoo.get_quote("AAPL"))
    show(
        "get_quotes(['AAPL','MSFT','SPY','NOTAREALSYMBOL'])",
        yahoo.get_quotes(["AAPL", "MSFT", "SPY", "NOTAREALSYMBOL"]),
    )
    for symbol in QUOTE_KINDS:
        show(f"get_quote({symbol!r})", yahoo.get_quote(symbol))

    hist = yahoo.get_history("AAPL", period="5d", interval="1d")
    hist_preview = {**hist, "rows": hist["rows"][:2]}
    show("get_history('AAPL', 5d/1d) [first 2 rows]", hist_preview)

    show("get_company_info('AAPL')", yahoo.get_company_info("AAPL"))
    show(
        "get_financials('AAPL', income/annual)",
        yahoo.get_financials("AAPL", statement="income", freq="annual"),
    )

    divs = yahoo.get_dividends("AAPL")
    divs_preview = {
        "symbol": divs["symbol"],
        "dividends": divs["dividends"][-3:],
        "splits": divs["splits"][-3:],
    }
    show("get_dividends('AAPL') [last 3]", divs_preview)

    news = yahoo.get_news("AAPL", limit=3)
    show("get_news('AAPL', limit=3)", news)
    # "ticker" is the normal case since yfinance 1.8.0. "search" for AAPL
    # means Yahoo dropped the news route again, as it did in October 2026
    # (yfinance issue #3004), and get_news lives on the fallback.
    print(f"get_news source: {news['source']}")
    show("get_recommendations('AAPL')", yahoo.get_recommendations("AAPL"))

    opts = yahoo.get_options("AAPL")
    show("get_options('AAPL') [expirations]", opts)
    if opts.get("expirations"):
        first = opts["expirations"][0]
        chain = yahoo.get_options("AAPL", expiration=first)
        chain_preview = {
            "symbol": chain["symbol"],
            "expiration": chain["expiration"],
            "calls": chain["calls"][:2],
            "puts": chain["puts"][:2],
        }
        show(f"get_options('AAPL', {first}) [first 2 each]", chain_preview)

    earnings = yahoo.get_earnings("AAPL", limit=4)
    show(
        "get_earnings('AAPL', limit=4)",
        {
            "symbol": earnings["symbol"],
            "earnings_dates": earnings["earnings_dates"][:2],
            "earnings_history": earnings["earnings_history"][:2],
        },
    )
    # In the future or in the last quarter. A date years back means the calendar
    # was cut at the wrong end.
    print("first earnings_date:", earnings["earnings_dates"][:1])

    show("get_estimates('AAPL')", yahoo.get_estimates("AAPL"))

    ud = yahoo.get_upgrades_downgrades("AAPL", limit=3)
    show("get_upgrades_downgrades('AAPL', limit=3)", ud)

    holders = yahoo.get_holders("AAPL", limit=3)
    show(
        "get_holders('AAPL', limit=3)",
        {
            "symbol": holders["symbol"],
            "major_holders": holders["major_holders"],
            "institutional_holders": holders["institutional_holders"][:2],
            "mutualfund_holders": holders["mutualfund_holders"][:2],
        },
    )

    insider = yahoo.get_insider_activity("AAPL", limit=3)
    show(
        "get_insider_activity('AAPL', limit=3)",
        {
            "symbol": insider["symbol"],
            "transactions": insider["transactions"][:2],
            "purchases_summary": insider["purchases_summary"],
            "roster": insider["roster"][:2],
        },
    )

    show("get_sec_filings('AAPL', limit=3)", yahoo.get_sec_filings("AAPL", limit=3))
    show("get_calendar('AAPL')", yahoo.get_calendar("AAPL"))

    show(
        "get_financials('AAPL', income/ttm)",
        yahoo.get_financials("AAPL", statement="income", freq="ttm"),
    )

    shares = yahoo.get_shares("AAPL", limit=3)
    show("get_shares('AAPL', limit=3)", shares)

    # Fund data is ETF/fund-only; use SPY.
    fund = yahoo.get_fund_data("SPY", limit=3)
    show("get_fund_data('SPY', limit=3)", fund)

    sector = yahoo.get_sector("technology", limit=3)
    show(
        "get_sector('technology', limit=3)",
        {
            "key": sector["key"],
            "name": sector["name"],
            "overview": sector["overview"],
            "top_companies": sector["top_companies"],
            "industries": sector["industries"][:3],
        },
    )

    industry = yahoo.get_industry("semiconductors", limit=3)
    show(
        "get_industry('semiconductors', limit=3)",
        {
            "key": industry["key"],
            "name": industry["name"],
            "sector_key": industry["sector_key"],
            "top_companies": industry["top_companies"],
            "top_performing_companies": industry["top_performing_companies"],
        },
    )

    for market_key in ("US", "EUROPE"):
        market = yahoo.get_market(market_key)
        show(
            f"get_market({market_key!r})",
            {
                "key": market["key"],
                "status": market["status"],
                "count": market["count"],
                "indices": market["indices"][:3],
            },
        )

    # Two filters, a category and a range, the shape most screens take.
    screened = yahoo.screen(
        (("region", "eq", "us"), ("dividend_yield", "btwn", (3, 4))), limit=3
    )
    show("screen(region us, dividend_yield 3-4, limit=3)", screened)

    # get_sector's industry key, which the screener spells with an em dash.
    screened = yahoo.screen(
        (("industry", "eq", "software-infrastructure"), ("pe_ratio", "lt", 40)),
        sort_by="pe_ratio",
        sort_desc=False,
        limit=3,
    )
    show("screen(industry software-infrastructure, pe_ratio < 40, limit=3)", screened)


def timed_out(exc):
    """Whether a timeout stands anywhere in the causes of ``exc``."""
    while exc is not None:
        if isinstance(exc, TIMEOUTS):
            return True
        exc = exc.__cause__
    return False


def yahoo_down(exc):
    """Whether Yahoo's outage page stands anywhere in the causes of ``exc``.

    Only that page, in the three forms it takes: the decode error of reading
    it as data, yfinance's own sentence for it, and a search that came back
    empty with Yahoo counted as not reached. A search that answered with an
    error body reached Yahoo and is no outage. Any other answer that is no
    JSON can come from a new version of ``curl_cffi`` and ends the run like
    any other failure.
    """
    while exc is not None:
        if isinstance(exc, json.JSONDecodeError) and OUTAGE_PAGE in exc.doc:
            return True
        if isinstance(exc, YFDataException) and YF_DOWN in str(exc):
            return True
        if isinstance(exc, yahoo.SearchFailed):
            answer = yahoo.last_answer()
            return answer is not None and not answer.reachable
        exc = exc.__cause__
    return False


def verdict(calls):
    """The run's exit code, once ``calls`` went through or Yahoo stopped it."""
    try:
        calls()
    except RateLimitError:
        print("\nRate-limited by Yahoo, so this says nothing about the versions.")
        return NO_VERDICT
    except ToolError as exc:
        if timed_out(exc):
            print(f"\n{exc}\nA timeout says nothing about the versions.")
            return NO_VERDICT
        if yahoo_down(exc):
            print(f"\n{exc}\nYahoo is down, which says nothing about the versions.")
            return NO_VERDICT
        raise
    if _empty:
        print("\nEmpty:", *_empty, sep="\n  ")
        return 1
    return 0


def main(argv):
    """Run the sections, then the answer sizes, and return the exit code.

    The sizes follow a verdict only, and their failure changes no code: the
    freshness check reads 1 as a real failure.
    """
    global _pause
    _pause = pause_from(argv)
    code = verdict(run)
    if code != NO_VERDICT:
        try:
            sizes()
        except Exception:  # noqa: BLE001 - a measurement must not change the verdict
            print("size measurement failed", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
