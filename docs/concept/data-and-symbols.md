# Concept: data source and symbols

Part of the [concept](../CONCEPT.md): sections 5 and 6.

## 5. Data source rules

- Single source: `yfinance`. No other provider, no direct HTTP scraping.
  The one URL the server names itself is Yahoo's quote endpoint, which
  `tickers.reachable` asks through yfinance's own session after an empty
  answer, to tell an outage from a missing symbol (§9).
- One cache layer: successful tool **results** are cached persistently with
  per-tool TTLs (see §8a). `yahoo.tickers.get_ticker` builds a new
  `yf.Ticker` for every call and shares none. The SDK runs the sync tools in
  worker threads, and a `Ticker` fills its lazily loaded fields without a
  lock, which yfinance promises nothing about. Building one sends no request
  for a ticker. For an ISIN-shaped symbol the constructor looks it up through
  Yahoo's search, and yfinance keeps that answer in a cache file of its own.
  yfinance also remembers up to 64 of Yahoo's answers in the process, with
  no expiry, so a second `get_market` returned the prices and the trading
  status of the first without asking (measured 2026-12-17, yfinance 1.8.0).
  `yahoo.forget_requests` clears that memory, and the tool layer calls it
  once before every tool call, so each call asks Yahoo anew and the result
  cache stays the one place a repeat is saved. Within one call yfinance
  keeps what it fetched. A yahoo function called without the tool layer,
  as the sections of `tests/smoke.py` do, keeps yfinance's behaviour. Its
  answer sizes go through the tool layer.
  requests-cache is **not** usable here — yfinance uses curl_cffi and rejects
  caching sessions — so the result cache operates on our normalized output,
  not on HTTP responses.
- Symbol resolution (name / ticker / ISIN) uses `yfinance.Search`, and the same
  endpoint handles all three input kinds. The `search` tool calls it through
  `tickers.searched`, the one door to Yahoo's search, which turns an answer
  without results to read, an error body or Yahoo's outage page, into an
  error rather than an empty match (§9).
  For an ISIN passed as a symbol, `yf.Ticker` calls it on its own (see §6).

## 6. Symbol model

- All `get_*` tools pass the given `symbol` through to yfinance unchanged
  apart from trimming and uppercasing. The server itself resolves nothing
  and never assembles or rewrites a symbol.
- A symbol has at most 32 characters, which the schema says (`maxLength`), and
  must have the shape Yahoo uses: letters, digits and `. - ^ = &`, at least
  one letter or digit among them, as in `^GSPC`, `EURUSD=X`, `BRK-B`,
  `M&M.NS`. `yahoo.tickers.get_ticker` answers
  anything else with `SymbolNotFoundError` before yfinance is asked, since the
  symbol goes into the path of Yahoo's URLs. A symbol that is empty after
  trimming is refused with a `ToolError` that asks for one, and so are an
  empty search query and an empty sector, industry or market key. 128 symbols from 25 live
  searches across markets, futures, currencies and crypto all fit, checked
  2026-09-30.
- In practice that accepts both a **Yahoo ticker** (`AAPL`, `SAP.DE`) and a
  **plain ISIN** (`US0378331005`). The ISIN is resolved by yfinance, not by
  this server and not by the data endpoints: `yf.Ticker` recognises anything
  shaped like an ISIN (`^[A-Z]{2}[A-Z0-9]{9}[0-9]$`), looks it up through
  Yahoo's search in its constructor and uses the ticker found from then on.
  Probed 2026-08-16: all 18 symbol-taking tools return correct data for an ISIN.
  It still rests on an unofficial search endpoint, so it is **observed
  behaviour, not a guarantee** — it did not work at all when this section was
  first written, and it can change back. When the search finds nothing the
  constructor raises, and the tool answers with `SymbolNotFoundError`. When
  the search gave no answer to read, an error body or Yahoo's outage page,
  the tool says that instead, since the ISIN may well exist (§9).
- A **name**, of a company or of a fund, is not a symbol. Callers resolve one
  via `search` and pass back the `symbol` it returns.
- Every tool echoes the `symbol` it was given, uppercased, so the answer can
  always be matched to the question. `get_company_info` is the one tool that
  also learns Yahoo's resolved ticker, and reports it as `resolved_symbol` when
  it differs from the input — an ISIN in returns the ISIN plus the ticker it
  stands for.
- **WKNs resolve nowhere**, not through the tools and not through `search`
  (five probed, zero hits). Yahoo has no lookup for them.
