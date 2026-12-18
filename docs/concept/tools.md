# Concept: tools

Part of the [concept](../CONCEPT.md): section 7.

## 7. Tools

All tools are read-only, and each one carries the MCP annotations
`readOnlyHint: true` and `openWorldHint: true` (one shared `ToolAnnotations`
in `tools/_base.py`, set by `register_tool`), except `server_status`, which
asks Yahoo nothing and carries `openWorldHint: false`. `destructiveHint` and
`idempotentHint` are omitted because the spec defines them only for tools
that are not read-only. Each tool also has a short `title` (e.g. "Stock
screener" for `screen`), which a client shows a person in place of the name.
The model reads the name and the description, not the title. `symbol`
always means a Yahoo ticker or an ISIN (see §6). The four exceptions among
the data tools are `get_sector` / `get_industry`, which take a
sector/industry **key** (e.g. `technology`, `semiconductors`), `get_market`,
which takes a market key (e.g. `US`), rather than a symbol, and `screen`,
which takes filters and returns symbols. `server_status` takes none of
these, it describes the server (see the end of the table).

| Tool | Inputs | Output (shape) |
|------|--------|----------------|
| `search` | `query` (name/ticker/ISIN, at most 200 characters), `limit` 1-25 (=8) | list of `{symbol, name, exchange, type, sector, industry}` |
| `get_quote` | `symbol` | `{symbol, currency, exchange, quoteType, lastPrice, previousClose, open, dayHigh, dayLow, lastVolume, marketCap, 50/200d avg, yearHigh/Low, yearChange}` |
| `get_quotes` | `symbols[]` (≤50) | `{count, quotes[{symbol, currency, lastPrice, previousClose, open, dayHigh, dayLow, marketCap}], not_found[], truncated}` |
| `get_history` | `symbol`, `period` (=1mo), `interval` (=1d), `start?`, `end?` | `{symbol, interval, period, start, end, count, truncated, rows[]}` (OHLCV, ≤250 rows, tail kept) |
| `get_company_info` | `symbol` | curated profile + key statistics, with `currency` for the price and `financialCurrency` for the statements, plus `resolved_symbol` when the input resolves to a different ticker (i.e. for an ISIN, see §6) |
| `get_financials` | `symbol`, `statement` (income/balance/cashflow), `freq` (annual/quarterly/ttm — ttm income/cashflow only) | `{symbol, statement, freq, rows[]}` (every line item, columns = period-end dates as `YYYY-MM-DD`, equity-only) |
| `get_dividends` | `symbol` | `{symbol, dividends[], splits[]}` (both empty for an instrument that never paid or split, an unknown symbol raises) |
| `get_news` | `symbol`, `limit` 1-50 (=10) | `{symbol, count, source, articles[{title, summary, publisher, published, url}]}` (`source` `ticker`, or `search` when the ticker has none: the articles Yahoo's search tags with the symbol, `summary` null) |
| `get_recommendations` | `symbol` | `{symbol, price_targets, recommendation_trend[]}` (trend rows keyed by `period`, equity-only) |
| `get_options` | `symbol`, `expiration?` | without `expiration`: `{symbol, expirations[]}`, with it: `{symbol, expiration, truncated, calls[], puts[]}` (≤60 strikes per side, centred on the money, rows keyed by `contractSymbol`) |
| `get_earnings` | `symbol`, `limit` 1-50 (=12), `methodology` `gaap`/`normalized` (=Yahoo's default) | `{symbol, earnings_dates[], earnings_history[]}` (equity-only, `methodology` applies to the history and each row names it) |
| `get_estimates` | `symbol`, `methodology` `gaap`/`normalized` (=Yahoo's default) | `{symbol, earnings_estimate[], revenue_estimate[], eps_trend[], eps_revisions[], growth_estimates[]}` (equity-only, `methodology` applies to the three EPS tables and each row names it) |
| `get_upgrades_downgrades` | `symbol`, `limit` 1-100 (=50) | `{symbol, changes[]}` (rating changes, newest first, equity-only) |
| `get_holders` | `symbol`, `limit` 1-100 (=25) | `{symbol, major_holders[], institutional_holders[], mutualfund_holders[]}` (top holders first, equity-only) |
| `get_insider_activity` | `symbol`, `limit` 1-100 (=50) | `{symbol, transactions[], purchases_summary[], roster[]}` (transactions newest first, equity-only) |
| `get_sec_filings` | `symbol`, `limit` 1-100 (=25) | `{symbol, count, filings[{date, type, title, url, exhibits}]}` (equity-only) |
| `get_calendar` | `symbol` | `{symbol, calendar{}}` (next earnings/dividend dates + estimate ranges, whether the earnings date is still an estimate, equity-only) |
| `get_shares` | `symbol`, `start?`, `end?`, `limit` 1-250 (=50) | `{symbol, count, shares[{date, shares}]}` (most recent kept, last 18 months unless `start` is given) |
| `get_fund_data` | `symbol`, `limit` 1-100 (=25) | `{symbol, description, fund_overview, key_figures{expense_ratio, category_expense_ratio, holdings_turnover, total_assets, ytd_return, three_year_average_return, five_year_average_return}, asset_classes, sector_weightings, top_holdings[]}` (fund/ETF-only, ratios and returns as fractions, a figure Yahoo lacks left out) |
| `get_sector` | `key` (sector key, at most 64 characters), `limit` 1-100 (=25) | `{key, name, index_symbol, overview, top_companies[], top_etfs, top_mutual_funds, industries[]}` (module-level, not a symbol) |
| `get_industry` | `key` (industry key, at most 64 characters), `limit` 1-100 (=25) | `{key, name, index_symbol, sector_key, sector_name, overview, top_companies[], top_performing_companies[], top_growth_companies[]}` (module-level, not a symbol) |
| `get_market` | `key` (market key, at most 64 characters, =US) | `{key, status, count, indices[{symbol, shortName, fullExchangeName, marketState, regularMarketPrice, regularMarketPreviousClose, regularMarketChange, regularMarketChangePercent}]}` (module-level, `status` only for `US`, null elsewhere) |
| `screen` | `filters[{field, op, value}]` (up to 10, all must hold), `sort_by` (=market_cap), `sort_desc` (=true), `limit` 1-100 (=25), `offset` 0-9900 (=0) | `{total, count, offset, matches[{symbol, name, exchange, currency, price, change_percent, market_cap, pe_ratio, price_to_book, eps, dividend_yield, change_52w_percent, avg_volume_3m}]}` (empty columns left out, module-level, see §12) |
| `server_status` | `details` (=false) | plain text, one `key: value` per line: `name`, `version`, `transport`, `python`, `mcp`, `uptime_seconds`, and with `details` the lines `details:`, `yfinance` (the installed version, which can differ between two installations of one server version) and `upstream:` with `reachable` (yes/no/unknown), `checked_seconds_ago` (or `never`) and `rate_limited` (yes/no/unknown), no `token_set`, since Yahoo is a public API and takes no key |

`server_status` never asks Yahoo. Its upstream lines say how the last
request ended, which `yahoo/tickers.py` remembers (`last_answer`): reached
when an upstream block ran through, ended in `not_found`, yfinance raised
about the data, Yahoo answered with an HTTP status or held the server off
with a rate limit, not reached on a network error. `rate_limited` is `yes`
when that last answer was a rate limit (yfinance's `YFRateLimitError`, or an
HTTP 429 that passed it unconverted) and `no` for any other ending, so the
next answer that comes through sets it back. Yahoo's own text never appears,
only these values. A cached result asks nobody and changes nothing, and
after a restart all three read `unknown` and `never` until the first
request. The tool's description says that an
answer holds for the moment it was given, so a model asks again after a
restart or an update rather than quote an earlier version.

### Parameter descriptions

Every tool parameter carries a human-readable description and constraints via
`Annotated[..., Field(description=..., ge=..., le=...)]` so the client receives
a precise input schema. Closed sets such as the valid `interval` or
`statement` values are listed in the parameter's description, not as a schema
`enum`, and a value outside the set is refused by the tool with a message that
names the set. The listing goes out without the `title` keys pydantic puts on
every argument model and field (`_Server.list_tools` strips them), since a
client shows the tool's own title and the model reads descriptions.
The description is the docstring without its indentation and its last line
end, the same text on every Python version. The SDK would take the
docstring as it stands, which keeps the indentation before Python 3.13.

### What a tool costs

Every client loads the definition of every tool in every session, whether
the model calls the tool or not, so a longer description costs something in
each conversation. The table counts each entry of `tools/list` as the
server sends it, in characters of compact JSON: the name, the title, the
description, the input and output schema and the hints. That is the number
`scripts/sync_tool_sizes.py` writes and `tests/test_tool_sizes.py` holds, so a
changed docstring needs the script run again.

The tokens are an estimate, the characters divided by four, a rule of thumb
for English text. They are no count by a model's tokenizer. A model counts
in its own tokens, and the client decides how much of a definition reaches
it, so the estimate gives the order of size and not the bill.

<!-- tool-sizes: written by scripts/sync_tool_sizes.py -->

| Tool | Description | Definition | Tokens, estimated |
|------|------------:|-----------:|------------------:|
| `search` | 287 | 882 | 220 |
| `get_quote` | 635 | 1,051 | 263 |
| `get_quotes` | 446 | 906 | 226 |
| `get_history` | 658 | 1,792 | 448 |
| `get_company_info` | 591 | 1,023 | 256 |
| `get_financials` | 546 | 1,310 | 328 |
| `get_dividends` | 524 | 957 | 239 |
| `get_news` | 403 | 933 | 233 |
| `get_calendar` | 489 | 920 | 230 |
| `get_shares` | 249 | 1,126 | 282 |
| `get_recommendations` | 500 | 942 | 236 |
| `get_earnings` | 612 | 1,610 | 402 |
| `get_estimates` | 445 | 1,327 | 332 |
| `get_upgrades_downgrades` | 324 | 884 | 221 |
| `get_holders` | 308 | 877 | 219 |
| `get_insider_activity` | 290 | 867 | 217 |
| `get_sec_filings` | 325 | 867 | 217 |
| `get_options` | 422 | 1,051 | 263 |
| `get_fund_data` | 531 | 1,080 | 270 |
| `get_sector` | 399 | 1,045 | 261 |
| `get_industry` | 327 | 924 | 231 |
| `get_market` | 501 | 1,016 | 254 |
| `screen` | 1,633 | 3,092 | 773 |
| `server_status` | 358 | 713 | 178 |
| **24 tools** | 11,803 | **27,195** | **6,799** |

The 7 prompts add 2,504 characters in `prompts/list`.

<!-- /tool-sizes -->

### What an answer costs

An answer costs only when the tool is called, and its size depends on the
symbol and on what Yahoo has that day. The table is a measurement and no
test checks its numbers: one call per tool on 2026-12-18 with the defaults
of every other argument, counted in characters of the text block a client
receives, the tokens estimated as above. `uv run python tests/smoke.py`
prints the same calls with today's numbers at its end. A test only holds
that every tool has a row here and a call in the smoke run.

Each answer goes out twice, as that text block and as `structuredContent`
(`_packed` in `tools/_base.py`), so the whole result is larger, 750
characters against the 309 of the text block for `get_calendar`. What of it
reaches the model is up to the client. Claude Desktop hands it the text.

| Tool | Call | Characters | Tokens, estimated |
|------|------|-----------:|------------------:|
| `search` | query "Microsoft" | 742 | 186 |
| `get_quote` | MSFT | 334 | 84 |
| `get_quotes` | MSFT, AAPL, SAP.DE, VWCE.DE, BTC-USD | 809 | 202 |
| `get_history` | MSFT | 4,043 | 1,011 |
| `get_history` | MSFT, period 1y | 47,754 | 11,938 |
| `get_company_info` | MSFT | 2,534 | 634 |
| `get_financials` | MSFT | 6,639 | 1,660 |
| `get_dividends` | KO | 14,171 | 3,543 |
| `get_news` | MSFT | 5,711 | 1,428 |
| `get_calendar` | MSFT | 309 | 77 |
| `get_shares` | MSFT | 2,889 | 722 |
| `get_recommendations` | MSFT | 426 | 106 |
| `get_earnings` | MSFT | 1,908 | 477 |
| `get_estimates` | MSFT | 2,838 | 710 |
| `get_upgrades_downgrades` | MSFT | 9,629 | 2,407 |
| `get_holders` | MSFT | 3,783 | 946 |
| `get_insider_activity` | MSFT | 13,862 | 3,466 |
| `get_sec_filings` | MSFT | 9,369 | 2,342 |
| `get_options` | MSFT, no expiration | 332 | 83 |
| `get_fund_data` | SPY | 1,811 | 453 |
| `get_sector` | technology | 5,135 | 1,284 |
| `get_industry` | semiconductors | 4,193 | 1,048 |
| `get_market` | US | 1,864 | 466 |
| `screen` | region us, dividend yield 3 to 4 | 7,433 | 1,858 |
| `server_status` | no arguments | 109 | 27 |
