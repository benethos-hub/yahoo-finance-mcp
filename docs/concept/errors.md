# Concept: error handling

Part of the [concept](../CONCEPT.md): section 9.

## 9. Error handling

- Expected failures raise a `ToolError` subclass with a concise message
  (surfaced to the client, never a raw traceback).
  - `SymbolNotFoundError` — unknown symbol / empty result. It names the
    symbol trimmed and upper-cased, as every answer echoes it, whatever form
    the caller passed.
  - `RateLimitError` — Yahoo throttling (`YFRateLimitError` is mapped to it via
    `yahoo.tickers.wrap_upstream`).
- All upstream exceptions are normalized through `wrap_upstream`: a rate
  limit becomes `RateLimitError`, yfinance's own exceptions keep their text
  behind the operation's message, an HTTP error status is named by its
  number ("Yahoo answered HTTP 401."), the page Yahoo serves while it is
  down as an outage, and a network error or anything unexpected is named
  by class only (§4 says why). An HTTP 429 that reaches the server past
  yfinance's own `YFRateLimitError` is a `RateLimitError` as well, which
  `server_status` counts, the call's log line names and the smoke run reads
  as no verdict. yfinance 1.9 converts every 429 itself, so this holds for
  a later version that lets one through.
  The yahoo functions run their yfinance calls inside the
  `tickers.upstream(message)` context manager, which does exactly that. Its
  `not_found=` names the exceptions that mean the symbol simply has no such
  data, yfinance's `YFDataException` for the fund data of a stock say, and
  those become a `SymbolNotFoundError` instead, a rate limit excepted.
  `not_found_reason=` gives such an error its reason in place of the advice
  to look the symbol up, as `get_fund_data` does for a stock, while
  `not_found_status=404`, the status its route answers an unknown symbol
  with, keeps the advice. The
  `Ticker` constructor is
  covered as well: an ISIN-shaped string Yahoo cannot resolve raises there
  and becomes a `SymbolNotFoundError`, and in `get_quotes` such a symbol is
  listed under `not_found` instead of failing the batch. The constructor
  resolves an ISIN through Yahoo's search, which yfinance reads without
  its HTTP status, so an error status looked like an ISIN without a match.
  `tickers.searched` looks at the search's answer once more, from
  yfinance's memory and without a request: a real answer carries `quotes`,
  also an empty one, and one without them is an error, Yahoo's error body
  counted as reached and its page as not. `search` and the fallback of
  `get_news` to the search read it through the same function, where both
  answered no results or no news before. Every call to Yahoo's search goes
  through that function, and `tests/test_layers.py` fails on `yf.Search`
  named in any module but `tickers.py`.
- An argument Yahoo would answer with no rows is checked before the call,
  because no rows reads as an unknown symbol. That covers `statement` and
  `freq` of `get_financials`, the sector, industry and market keys, and the
  arguments of `get_history`: `interval` from a fixed set, `period` listed or
  shaped as a count of d, wk, mo or y (Yahoo serves `7mo` and `3y` too) of at
  most 100 years, past which yfinance fails or Yahoo answers empty, and
  `start`/`end` as real dates written `YYYY-MM-DD`, with `end` after `start`
  and `start` not after today.
  yfinance's `end` is exclusive, so the same day twice is no day at all, and
  the description says so. `get_shares` takes its dates through the same
  check, `tickers.checked_range`, and `get_options` its `expiration` through
  `tickers.checked_date` before it is looked for among the listed dates.
  One that is not listed is refused with the first ten listed dates. Each
  is checked only when it is used, so `period` is not checked next to
  `start`. An `end` without a `start` is dropped, and the answer then names
  the `period` and no `end`. With a `start` it names the range and `period`
  null.
  Valid arguments can still come back empty: Yahoo keeps 1m bars for 8 days,
  2m to 90m for 60 and the hourly bars for 730. No intraday rows is therefore
  a `ToolError` naming that reach and the symbol as the other possibility,
  not a `SymbolNotFoundError`. The same goes for a range with a `start` that
  comes back empty from daily or longer bars, or from `get_shares`: the
  message (`tickers.empty_range`) names the range first, which may lie after
  the symbol's last data point, and an unknown symbol second. Without a
  `start` an empty answer is still an unknown symbol. yfinance reads the
  share series of an error body it does not know, an HTTP 503 say, outside
  its own checks and raises a `KeyError`. `get_shares` takes that as an
  answer without a series, asks Yahoo once more like any empty answer, and
  otherwise says so, not as an unexpected error with a traceback.
- An outage can come back empty as well. yfinance answers a failed request
  with nothing, and with `hide_exceptions`, its default, it catches an HTTP
  error status at its quote endpoints too, so a network error or a refused
  session key (crumb) read as an unknown symbol, as a stock that never paid,
  which the result cache then kept, or as an ETF without single-stock data.
  Every empty answer that would end in a `SymbolNotFoundError` asks Yahoo
  once more before it stands, through `tickers.reachable`, and so does an
  empty sector, industry or market before "Yahoo returned nothing", since
  yfinance catches every failure of their request, a rate limit included: it asks Yahoo's
  quote endpoint `v7/finance/quote` through yfinance's own session, which
  raises an HTTP status, a network error and the outage page alike, where an
  unknown symbol gets HTTP 200 and an empty result (measured 2026-12-18). A
  sector, industry or market has no symbol of its own, so its look goes to
  `^GSPC`. It
  costs one request, on an empty answer only, and one per `get_quotes` call.
  An option chain with neither calls nor puts for an expiration Yahoo lists
  asks the same and is then an error that asks to try again, not an empty
  chain, since an error is never kept in the result cache.
  An HTTP status, a network error or a rate limit then goes through
  `wrap_upstream` like any other.
- Yahoo's own outage is no network error. Its endpoints answer HTTP 200 with
  an HTML page ("Will be right back"), and yfinance either answers with
  nothing or raises the `json.JSONDecodeError` of reading the page as data.
  `tickers.OUTAGE_ERRORS` names three: a network error (`OSError`), the
  decode error of the page, and `SearchFailed`, the cause of a search that
  answered with nothing to read. `get_quotes` takes each as an outage,
  `reachable` raises the error of the first two, which are all its probe
  can meet, and `wrap_upstream` turns the decode error into "Yahoo answered with a page
  instead of data and may be down", without the page's text. `get_quotes`
  ends the whole call on any of them, as on a rate limit, since every further symbol would end the same
  way. Any other failure costs only its symbol, unless no quote came at
  all: the call then reports that failure rather than listing every symbol
  as not found. Before, eleven tools reported an unexpected
  `JSONDecodeError` with a traceback in the log, and the rest an unknown
  symbol or a stock that never paid. `server_status` reads the request as
  not reached, and so does every tool that reads Yahoo's search, `search`,
  an ISIN and the news. Where yfinance sees the page itself, in the search,
  the market summary, the lookup, a price history and the news, it raises
  its own sentence, `*** YAHOO! FINANCE IS CURRENTLY DOWN! ***`.
  `wrap_upstream` reads that as the same outage, with the same text and
  Yahoo not reached, where `get_market` passed it on as it came.
  yfinance's own switch, `raise_errors`, is deprecated, and its replacement
  `hide_exceptions` holds for every call at once.
- `ToolError` derives from the SDK's own `ToolError`, and that is what carries
  the text. Since `mcp` 2.1.0 anything else raised from a tool is treated as
  unexpected: logged with a traceback, and reported to the client as
  `Error executing tool <name>` with the message dropped. A plain `Exception`
  base therefore silences every message in `errors.py`, which is what happened
  in 0.5.0 and is fixed in 0.5.1. The client gets a `ToolError` as an error
  result reading `Error executing tool <name>: ` and the message. The SDK
  notes it on its `mcp` logger at INFO, which is held at WARNING (§4), so
  only the call's own line records it.
- An argument that breaks its schema, a symbol past 32 characters or a
  `limit` past its bound say, never reaches the tool. The SDK refuses it
  with `Error executing tool <name>: ` and pydantic's message, which since
  `mcp` 2.4.0 names the field and the rule but not the value, and of a list
  only the first refused entry. An argument the tool does not have is
  refused by `server.py` with the arguments it has (§7). Either writes
  `<tool> refused arguments:` at WARNING, the first with the field paths,
  the second with the words `unknown argument`, since the name is the
  caller's text. An optional
  text argument is taken as the text it is, so `"null"` for `start` is a
  date the tool refuses, not a missing argument.
