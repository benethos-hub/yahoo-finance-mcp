# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.17.4] - 2027-01-01

### Fixed

- Ctrl+C ends a server that runs over stdio. It ran on until the client
  sent another line or closed the pipe, and on Linux a second Ctrl+C in a
  terminal ended it with a traceback. It now logs `Stopped by an interrupt`
  and exits with 130 at once. An MCP client closes the pipe or sends
  SIGTERM, and both ended the server before as well.

### Changed

- `curl_cffi` 0.18.0 (was 0.17.1), with the window raised to `~=0.18.0`,
  which reaches everyone who installs the package. `yfinance` fetches all
  its data from Yahoo through it. It refuses header names and values with
  line breaks, and keeps the certificates for an HTTPS proxy apart from
  those for the target. Certificates named in `SSL_CERT_FILE`,
  `CURL_CA_BUNDLE` or `REQUESTS_CA_BUNDLE` reach Yahoo as before.
- Lock refresh: `anyio` 4.17.0 (was 4.16.0), under `mcp`, which runs every
  tool call in one of its worker threads. A stdio server whose client
  closes the pipe during a call ends as before, once the call is done.
- Lock refresh: `numpy` 2.6.0 (was 2.5.5), under `pandas`, on Python 3.12
  and newer, Python 3.11 stays on 2.4.6, and `sse-starlette` 5.0.1 (was
  5.0.0), which streams both HTTP transports. The answers, the streams and
  the stop with open streams are the same as before. These refreshes reach
  the container image and the pinned Claude Desktop bundle. An index
  installation resolves them on its own.
- Lock refresh: `attrs` 26.2.0 (was 26.1.0), which `mcp` installs for its
  client half. This server never loads it. It reaches the container image
  and the pinned Claude Desktop bundle.
- `typer` 0.35.0 (was 0.30.3) in the development group. It reaches nobody
  who installs the package.

## [0.17.3] - 2026-12-28

### Fixed

- Over streamable HTTP the server now stops while a client of protocol
  2026-07-28 waits for changes. Such a client keeps a request open
  (`subscriptions/listen`), and the server waited for its end without
  limit, so `docker stop` ended only when Docker killed the container. The
  tools and prompts never change while the server runs, so it no longer
  offers these streams, and a client that asks for one gets "Method not
  found" (-32601).

### Changed

- Lock refresh: `sse-starlette` 5.0.0 (was 4.0.3), under `mcp`, which
  streams both HTTP transports through it. The major refuses line breaks in
  the ID and the name of an event, and neither carries any here, and it
  detects the stop of the server in a new way. The streams, the sessions
  and the stop with open streams are the same as before.
- Lock refresh: `annotated-types` 0.9.0 (was 0.8.0), under `pydantic`,
  with the same tool definitions as before, and `httpx2` and `httpcore2`
  2.18.4 (was 2.18.2), the HTTP client under `mcp`, through which this
  server sends nothing. These refreshes reach the container image and the
  pinned Claude Desktop bundle. An index installation resolves them on its
  own.
- `typer` 0.30.3 (was 0.30.1) in the development group. It reaches nobody
  who installs the package.

## [0.17.2] - 2026-12-27

### Changed

- Lock refresh: `sse-starlette` 4.0.3 (was 4.0.1), under `mcp`, which
  streams both HTTP transports through it. A heartbeat now waits until the
  response headers are out. The streams, the sessions and the stop with an
  open stream are the same as before.
- Lock refresh: `peewee` 4.5.5 (was 4.5.4), under `yfinance`, which keeps
  its small cache files with it. The files written by either version are
  read by the other.
- Lock refresh: `httpx2` and `httpcore2` 2.18.2 (was 2.18.1), the HTTP
  client under `mcp`, through which this server sends nothing, and
  `rpds-py` 2026.12.2 (was 2026.9.1), under `jsonschema`. The new `rpds-py`
  needs Python 3.12, so Python 3.11 stays on 2026.9.1. These refreshes
  reach the container image and the pinned Claude Desktop bundle. An index
  installation resolves them on its own.
- `typer` 0.30.1 (was 0.29.5), `python-dotenv` 1.2.5 (was 1.2.4) and
  `coverage` 7.18.1 (was 7.18.0) in the development group. They reach
  nobody who installs the package.
- The `Dockerfile` pins the current index of `python:3.15-slim`, in which
  only the riscv64 image moved. The amd64 and arm64 images the project
  publishes are built on the same base as before.

## [0.17.1] - 2026-12-23

### Changed

- **README:** the settings section says that an unusable `YF_MCP_PORT`
  under stdio falls back with a warning, as the table row above it implies.
  The tool table says that `get_market` brings the trading status for US
  only.
- Lock refresh: `mcp` and `mcp-types` 2.4.1 (was 2.4.0). Over streamable
  HTTP under protocol 2026-07-28 a request body nested too deeply, or one
  that starts with a byte order mark, now gets "Parse error" (-32700), as
  the older revisions already answered. The status stays 400. The tool
  definitions, results and error texts are the same as with 2.4.0.
- Lock refresh: `peewee` 4.5.4 (was 4.5.3), under `yfinance`, which keeps
  its small cache files with it. The files written by either version are
  read by the other. Both refreshes reach the container image and the
  pinned Claude Desktop bundle. An index installation resolves them on its
  own.
- `pygments` 2.21.1 (was 2.21.0), which only `pytest` and `mcp[cli]` of
  the development group pull in, fixes slow and endless highlighting of
  crafted input. It reaches nobody who installs the package.

## [0.17.0] - 2026-12-19

### Added

- **README:** the section on the built-in prompts names the two finance
  skills that work with this server's tools, with a link to where they
  are installed from. The server itself serves no skills.
- `get_calendar` lists under `announced` what Yahoo shows as announced
  from the day before to about a month ahead, so an entry dated before
  today has passed, and the description says so: a dividend by its
  ex-date, a split with its ratio as new:old and a stock dividend with
  its percent. A dividend stands without its amount, since Yahoo writes
  the quote currency of the listing before the amount the company
  declared, "EUR 1.11" for the Xetra listing of a US company that
  declared 1.11 dollars. A call now asks Yahoo twice instead of once, and
  a symbol without a calendar but with an announced action now answers
  with an empty `calendar` and the list instead of an error, which the
  description says too.
  A list Yahoo's answer does not let yfinance read leaves the calendar
  standing with an empty list, and a ratio that is no finite number, or
  one too small for four decimal places, is passed on as Yahoo wrote it.
  A percent with a thousands separator is read whole, and one with a
  decimal comma is left out. A rate limit or an outage at the second
  request still ends the call.

### Changed

- An HTTP 429 that reaches the server past yfinance's own rate-limit error
  is a rate limit, with the message that says to wait and retry. It was
  named as "Yahoo answered HTTP 429.", so the call's log line left out the
  rate limit and the smoke run ended with 1, read by the daily check as
  broken newest versions, instead of 3. yfinance 1.9 converts every 429
  itself, so nobody meets this today.
- `YF_MCP_CACHE` turns the cache on for `1`, `true`, `yes` and `on` only,
  in any case. It was on for every value but `0`, `false`, `no`, `off` and
  an empty one, so a word that means off, `disabled` say, or a typo wrote
  the cache file its operator meant to forbid. Any other word now keeps the
  cache off, and the log says `Ignoring invalid YF_MCP_CACHE`. This reaches
  whoever set another word: the cache is off after the update, and the log
  names the value.
- The prompts `event_calendar` and `asset_analysis` read the new
  `announced` of `get_calendar`. `event_calendar` lists an announced split
  with its ratio and a stock dividend with its percent as events of their
  own, and `asset_analysis` names either with its date, one dated before
  today as past. The description of `event_calendar` names them as well,
  "Coming reports, dividend dates, splits and stock dividends, in date
  order.", where it named report and dividend dates only. The Claude
  Desktop bundles carry the new texts.
- `mcp` 2.4.0 (was 2.3.0), with the window raised to `~=2.4.0`, which
  together with `mcp-types` 2.4.0 reaches every installation. When a
  tool refuses its arguments, the error no longer repeats the value it
  was given (`input_value`, `input_type`), where 2.3.0 quoted its start
  and end and its type. Of a list with several entries it refuses, the
  error names the first only, where 2.3.0 named each. An optional text
  argument now arrives as it was sent: the text `null` for `start`,
  `end`, `expiration` or `methodology` counted as left out under 2.3.0
  and is refused now, with an error that says what the argument takes.
  Under Windows a line the server writes over stdio ends with a line
  feed alone, where 2.3.0 wrote a carriage return before it. The rest
  was compared with 2.3.0 over stdio, streamable HTTP in each protocol
  mode and SSE, and is the same: the tool definitions byte for byte, the prompts, the answer to
  `initialize`, every result and error text otherwise, the JSON-RPC
  error codes and this server's own log lines. Under the 2026-07-28
  revision a refused prompt is now answered with HTTP 200 instead of 400,
  its JSON-RPC error unchanged. The SDK drops the schema titles it
  generated itself, and `ScreenFilter` of `screen`, the one model of the
  server's own, leaves out its title itself, so the listing is the same.
- With `mcp` 2.4.0 the `Host` and `Origin` guard of the HTTP transports
  compares names without regard to case: a host written in capitals in
  `--allowed-hosts` or `--allowed-origins` now matches (the scheme of an
  origin stays lowercase), and so does a
  `Host` a client sends in capitals, where both got HTTP 421 or 403. An
  entry ending in `:*` stands for a port of digits only, so `localhost:80a`
  and `localhost:` are refused where they passed. A request with two
  `Host` or two `Origin` headers is refused with 421 or 403. The warning
  the SDK writes for a refused header quotes the value and cuts it at 256
  characters (`Invalid Host header: 'evil.example'`), where it wrote the
  value bare. Compared with 2.3.0 on the same requests.
- `--allowed-origins` takes the origin of a browser extension, exact or as
  the scheme wildcard `mcp` 2.4.0 understands, `moz-extension://*`. Such
  an origin names no host, so no `Host` list is derived from it any more,
  and a start over HTTP with such origins alone stops and asks for
  `--allowed-hosts`. Before, the host derived was the extension's id or
  `*`, and every request got HTTP 421.
- Lock refresh: `starlette` 1.11.2 (was 1.11.0), under `mcp`, which
  serves both HTTP transports through it. A route no longer matches a
  path that ends in an encoded line break, so a request to `/mcp%0A`
  gets 404 where 1.11.0 answered it as `/mcp`, and `/sse%0A` 404 where
  it got 405. Every request to the path itself answers as before. 1.11.2
  keeps two parameters in one path segment from matching each other's
  separator and refuses a path with a colon in `StaticFiles` on Windows.
  The server has neither, and both HTTP transports answered the same
  requests as with 1.11.1. It reaches the container image and the pinned
  Claude Desktop bundle. An index installation resolves it on its own.
- Lock refresh: `soupsieve` 4.1.6 (was 4.1.5), under `yfinance` through
  `beautifulsoup4`, with fixes to several CSS pseudo-classes and one that
  took quadratic time. yfinance parses Yahoo's consent page with
  BeautifulSoup and calls no CSS selector, so nothing changes here. It
  reaches the container image and the pinned Claude Desktop bundle. An
  index installation resolves it on its own.
- The container image is built on the `python:3.15-slim` index of
  2026-12-19 (digest `614f3605`, was `b70a7fb3`), a rebuild under the
  same tag for amd64, arm64, armv7, 386 and s390x, and later the same day
  for armv5 and ppc64le. On amd64 it carries the same Python 3.15.3, pip,
  OpenSSL 3.5.10 and the same 90 Debian packages as before. It reaches
  the container image only.
- A `*` in an allowed host, `*` or `*.example.com`, or in the host of an
  http or https origin, `http://*`, stops the start, stdio included. The
  SDK takes only `:*` at the end for any port and nothing else as a
  wildcard, so the server started and answered every request with 421.
- `YF_MCP_PORT` out of range, `70000` say, stops an HTTP start with a
  message that names `YF_MCP_PORT`, where it named `--port`, a flag
  nobody had set. Under stdio it is now recorded like a port that is no
  number. A path without a leading `/` names `--path or YF_MCP_PATH`.
- A tool refuses an argument it does not have, with an error that names
  the arguments it has. The SDK dropped it without a word, so
  `get_history` with `limit` answered the default period as if asked for
  it. A client that sends extra keys now gets an error. The tool
  definitions are the same byte for byte.
- An unusable `YF_MCP_TRANSPORT`, `http` or `streamable_http` for
  instance, stops the start with a message that names the variable and
  the three values it takes, whichever transport was meant. A
  `--transport` flag still wins over the variable, which is then not
  read. It fell back to stdio with a warning, and in the container image that ended the server at
  once on its closed stdin, so the container restarted it in a silent
  loop.
- The description of `get_shares` says that with `start` given an empty
  series is the error of the range, not the one for a symbol of another
  kind. `--help` says that an unusable `YF_MCP_TRANSPORT` stops the start,
  that a host takes no wildcard but `:*` for its port, that an exposed
  bind accepts any `Host` only with neither list, and that origins without
  an http or https one need `--allowed-hosts`.

### Fixed

- The start line over HTTP and the warning about an unguarded port write
  an IPv6 address in brackets, `http://[::1]:8000/mcp`, so the address can
  be copied as a URL. They wrote `http://::1:8000/mcp` before.
- An HTTP error status at Yahoo's search no longer reads as a search
  without a match. `search` answered an empty list, an ISIN read as an
  unknown symbol, `get_quotes` listed every ISIN as not found, and
  `get_news` answered no news, where yfinance had read Yahoo's error body
  as an empty search. Each now reports that the search answered with an
  error, and `get_quotes` ends the call as on any other outage. A search
  that finds nothing still answers an empty list. The page Yahoo serves
  while it is down reads at the search as it does at every other tool,
  "a page instead of data", and `server_status` counts it as not reached,
  where `search`, an ISIN and the news passed on yfinance's
  `*** YAHOO! FINANCE IS CURRENTLY DOWN! ***` and counted it as reached.
- An HTTP error status at Yahoo's share series no longer reads as a fault
  in the server. `get_shares` answered "unexpected KeyError" and logged a
  traceback, now it reports an error status as on every other tool, or
  that Yahoo's answer held no share series.
- A fault in code at one symbol of `get_quotes` is logged when another
  symbol answers, too. It stayed a symbol not found, and nothing reached
  the operator's log.
- An allowed host with a scheme, a path or no name before its port,
  `http://localhost:8000` or `localhost:8000/mcp`, and an http or https
  origin without a host, `http://:8000`, stop the start with a message.
  They were taken as given, and since no client sends such a `Host`,
  every request got HTTP 421.
- An allowed origin with an unbalanced bracket, `http://[::1` say, stops
  the start with the message every malformed origin gets. It ended the
  start with a traceback and exit 1. The message now says the scheme is
  written in lower case, since `HTTP://localhost:8000` read as a form
  that was wrong.
- `--host [::1]` binds the IPv6 loopback address under Linux too. The
  brackets went to the resolver, which knows no such name there, and the
  server failed after its start lines. Windows bound it as it was.
- `get_market` no longer answers an HTTP error status at Yahoo's market
  summary, a refused crumb or a 503, with an index row whose every field
  is null. yfinance reads that answer without its status, and Yahoo's
  error body counted as one index, a success the result cache kept.
- `get_sector` and `get_industry` report a rate limit, a network error
  or Yahoo's outage page as such. yfinance catches every failure of their
  request and answers with nothing, so each read as "Yahoo returned
  nothing" and `server_status` called Yahoo reachable. An empty sector,
  industry or market now asks Yahoo once more before it says so.
- `get_market` reports Yahoo's outage page as an outage, "Yahoo answered
  with a page instead of data and may be down", with `server_status`
  reading Yahoo as not reached. It passed on yfinance's own sentence,
  `*** YAHOO! FINANCE IS CURRENTLY DOWN! ***`, and counted Yahoo as
  reachable. The same holds wherever yfinance raises that sentence.
- `get_options` with an expiration Yahoo lists reports a chain without a
  single contract as an error, after asking Yahoo once more whether it is
  reachable. yfinance answers a failed request for a chain with nothing,
  and that came back as `calls` and `puts` both empty, a success the
  result cache then kept for ten minutes, by default.

### Security

- The result cache is readable by its owner only on Linux and macOS: the
  server creates its folder with mode 0700 and the file with 0600, where
  both followed the umask, mostly 0755 and 0644, and another user of the
  same machine could read which symbols were looked up. A cache folder or
  file that exists already keeps its permissions. Deleting the file, or a
  `chmod`, brings it in line. Windows and the container image were not
  affected.
- yfinance's own cache folder, `py-yfinance` in the user's cache
  directory, is created at the start with mode 0700 on Linux and macOS,
  whether the result cache is on or not. yfinance keeps the time zone of
  every ticker it read and every ISIN it resolved there, and created the
  folder with the umask's mode. A folder that exists already keeps its
  permissions.
- A traceback another library writes to the log keeps its frames and the
  class of each exception, but no longer their text. A malformed message
  on the SSE transport made the SDK log one whose last line was pydantic's
  error text, which quotes the body the caller sent.

## [0.16.0] - 2026-12-18

### Added

- `get_company_info` returns `financialCurrency`, the currency the
  statements are reported in, beside `currency`, the price's. For a
  foreign listing they differ, TSM is priced in USD and reports in TWD.
  The descriptions of `get_company_info` and `get_financials` say so, and
  `asset_analysis` names both and leaves price to sales out where they
  differ, instead of guessing from the scale.
- `docs/TOOL-SIZES.md` lists the size of every tool definition, in
  characters as the server sends it in `tools/list` and in tokens by a
  simple estimate, the characters divided by four, and the README states
  the total. The script `scripts/sync_tool_sizes.py` writes both, and a
  test holds them to the server. This reaches readers of the docs only.
- `tests/smoke.py` ends with the size of each tool's answer, one call
  per tool with its defaults, counted as the text block a client receives.
  `docs/TOOL-SIZES.md` lists them as a measurement of 2026-12-18, from 109
  characters for `server_status` to 47,738 for a year of `get_history`,
  and a release renews them. The section changes no exit code of the run.

### Changed

- **A bind host that is a name is resolved before the DNS-rebinding guard
  is decided.** A name whose every address is on this machine binds
  loopback and now keeps the guard on, as `127.0.0.1` always did: the
  machine's own name where the hosts file points it at 127.0.1.1, as
  Debian does, or a short spelling such as `127.1` on Linux. Before, the
  guard was off for it. The allow-list holds the name as it was given and
  the addresses it resolves to, so a client that uses either still
  passes. A client that reaches the server under another name gets
  HTTP 421 and needs `YF_MCP_ALLOWED_HOSTS`. An address, `localhost` and
  a set allow-list behave as before and ask no resolver, and a name with
  an address off this machine is exposed as before.
- Lock refresh: `platformdirs` 4.16.0 (was 4.15.1), under `yfinance`,
  which asks it for the cache folder only. The release refuses a null
  byte in the names it is given and fixes how duplicate and relative
  folders from environment variables are handled, none of which
  yfinance's one call reaches. The cache folder stays where it was. It
  reaches the container image and the pinned Claude Desktop bundle. An
  index installation resolves it on its own.
- Lock refresh: `starlette` 1.11.0 (was 1.10.0), under `mcp`, which
  serves both HTTP transports through it. The release decodes the text of
  a multipart form as UTF-8, sorts the `Allow` header of a 405 and turns
  typed `memoryview` chunks of a streaming response into bytes. The
  server takes no form and streams no `memoryview`, so its answers stay
  as they were. `python-multipart` 0.0.37 (was 0.0.36), under `mcp`,
  skips a preamble before the first boundary and refuses a bare LF in a
  part header, on forms the server does not take. `protobuf` 7.37.1 (was
  7.37.0), under `yfinance`, which needs it for its live price stream
  only, and the server opens none. Its notes name no change for Python.
  The three reach the container image and the pinned Claude Desktop
  bundle. An index installation resolves them on its own.
- typer 0.29.5 (was 0.29.4), which only `mcp[cli]` of the development
  group pulls in, fixes the validation of `Annotated` parameters, nothing
  the `mcp` command line uses here. It reaches nobody who installs the
  project.
- The container image is built with uv 0.14.0 (was 0.13.17), pinned by
  its index digest. The release marks many changes as breaking: a
  content-addressed cache, system certificates on macOS and Windows, the
  sizes an index reports as a download limit, and the removal of options
  deprecated long ago. The build runs `uv sync --frozen` on Linux from
  PyPI and uses none of them. The installed packages are the same as
  before, and `pyvenv.cfg` names the new uv. uv only installs the
  packages in the build stage and is not in the image that runs.
- The second look after an empty answer, which tells an outage from an
  unknown symbol for the history, the dividends, the share counts and the
  financial statements, no longer reads `fast_info`, which yfinance 1.9.0
  deprecates. It asks Yahoo's quote endpoint once, through yfinance's own
  session (see the HTTP status entry under Fixed), and the instrument's
  profile (`Ticker.info`) only where that session is missing.
- `get_quote` and `get_quotes` read the instrument's profile
  (`Ticker.info`) instead of `fast_info`. No field name and no schema
  changes, some values do. `marketCap` is there for a coin as well, and for
  a price in pence (GBp) it is in pounds while `currency` stays `GBp`. A
  mutual fund has no `open`, `dayHigh`, `dayLow` or `lastVolume` any more,
  where `fast_info` gave its price three times and a volume of 0. The 50-
  and 200-day averages are Yahoo's own, up to about one percent from what
  yfinance computed, and prices lose their float32 noise (408.8 rather
  than 408.79998779296875). `yearChange` is the last price against the
  close a year earlier from the unadjusted daily history, the one figure
  the server computes itself, since Yahoo's own 52-week change carried
  the wrong sign for EURUSD=X and GBPUSD=X. It costs `get_quote` one
  request more. The profile costs three requests a symbol where
  `fast_info` cost four to eight, so `get_quote` needs four and six symbols
  in `get_quotes` 18 instead of 37.
- The descriptions of `get_quote` and `get_quotes` no longer send a model
  to `get_company_info` for a coin's market cap, which both now carry.
  `get_quote` says that `yearChange` is a fraction against the close a year
  earlier, both say that a mutual fund has no open or day high/low, and
  `get_quote` that a price in pence goes with a market cap in pounds. The
  `asset_analysis` prompt drops the `get_company_info` call for a coin and
  divides a price in pence by 100 before it derives the share count.
- The description of `get_dividends` says when to use it, what a row
  holds, which tool has the next dates and the current yield, and that it
  returns the most recent 250 dividends and splits. It was one sentence,
  and a long payer such as O came back with 250 of 385 dividends without a
  word.
- The description of `get_history` says that its prices are adjusted for
  splits and dividends, which `yearChange` of `get_quote` is not, so the
  two give different changes for the same year. It names `get_quote` for
  the price right now, the fields of a row, and that the last row is the
  running session during trading hours.
- Seven descriptions name the tool to take instead, as the others do:
  `get_recommendations`, `get_upgrades_downgrades`, `get_earnings`,
  `get_estimates`, `get_calendar`, `get_holders` and
  `get_insider_activity`. `get_earnings` says that the surprise in
  `earnings_dates` is in percent and in `earnings_history` a fraction, and
  that `earnings_date` is in New York time, `get_recommendations` what the
  periods of its trend mean, `get_calendar` that a past ex-dividend date is
  the last one and what `Is Earnings Date Estimate` says. `get_news` says
  it gives no article text, and the `query` of `search` that a German WKN
  finds nothing.
- yfinance 1.9.0 (was 1.8.0), with the window raised to `~=1.9.0`. It
  reaches the container image, the pinned Claude Desktop bundle and an
  installation from the index. The income statement of `get_financials`
  has six rows more, annual and trailing, among them `Diluted EPS`,
  `Basic EPS`, `Diluted Average Shares`, `Basic Average Shares` and
  `Dividend Per Share`, which Yahoo had left empty under their old names
  (AAPL 33 to 39 rows, MSFT 41 to 47, SAP.DE 46 to 52). Balance sheet
  and cash flow stay as they were. `get_calendar` carries `Is Earnings
  Date Estimate`, whether Yahoo has the next report date confirmed yet.
  1.9.0 deprecates `fast_info` and warns on every use, and this server no
  longer reads it, so no warning reaches the log.
- The prompts `event_calendar`, `earnings_preview` and `asset_analysis` now
  read `Is Earnings Date Estimate` from `get_calendar`, which yfinance 1.9.0
  added, and name a report date that Yahoo only estimated as estimated.
- `etf_profile` describes its argument as a fund or ETF, with SPY as the
  example in place of a share, and always computes the one-year return,
  which Yahoo never reports for a fund. It says that `yearChange` of
  `get_quote` is the price alone, without distributions, and not that
  return.
- The description of `get_quotes` says when the call fails: only when no
  quote came back at all and a symbol failed, or when Yahoo is
  rate-limiting or down. It promised `not_found` without that condition.
- The start warning of the `sse` transport, the README and CONCEPT §4
  no longer promise its removal in a later release. It stays, deprecated,
  for as long as the MCP SDK serves it, as the entry for 0.15.0 says.
- The first step of every data recipe resolves "a name" rather than "a
  company name" through `search`, since a fund or an ETF has a name but no
  company behind it.
- `screen` takes a field, a text value and `sort_by` of up to 80
  characters, up from 64, so every field yfinance lists passes the schema.
  The longest,
  `altmanzscoreusingtheaveragestockinformationforaperiod.lasttwelvemonths`
  with 70 characters, was refused before Yahoo saw it, although Yahoo
  filters and sorts by it. A schema change: the four `maxLength` values of
  the tool's input schema read 80, and a client that cached the definition
  sees the new bound after it lists the tools again.
- The description of `get_sec_filings` says that a symbol without filings
  answers with an error that says so. It spoke of an empty result, which
  the tool never returns.
- The server's instructions count financial statements and share counts
  among the data that exists for single stocks only. `get_financials` and
  `get_shares` answer an ETF or a fund with that error as well, and the
  list named six kinds of data without them.

### Fixed

- `previousClose` of `get_quote` and `get_quotes` is the close of the
  previous session. `fast_info` gave another value for five of eight kinds
  of instrument, 439.32 for MSFT where the close was 422.29.
- `get_quotes` reports the failure when no symbol came back and at least
  one failed, rather than listing every symbol as not found.
- `asset_analysis` finds the diluted average shares of the last report
  again, which its check of the share count holds against the market cap.
  Under yfinance 1.8.0 the income statement had no such row.
- `get_recommendations` answers an ETF, a fund or a coin with the error the
  other equity-only tools give, which says the symbol is right and has no
  analyst data. It sent the model to the search tool for a symbol that was
  right, SPY, BTC-USD and VWCE.DE alike. Its description says so as well.
- The rules the five data prompts end with no longer say that London
  prices are in pence. Many London ETFs are quoted in pounds or dollars,
  VUSA.L in GBP and CSPX.L and VUSD.L in USD, and a model that followed
  the rule divided them by 100. The rule now goes by the currency: GBp is
  pence, GBP is pounds.
- A tool's description went out with the indentation of its docstring on
  Python 3.11 and 3.12, four spaces before every line after the first, and
  with a line end on every version. The SDK takes the docstring as it
  stands, and only Python 3.13 and later remove the indentation. The 24
  definitions were 812 characters longer on 3.11 than they are now and 48
  longer on 3.15. Every description is now the docstring without either,
  the same text on every version. The image runs on 3.15.
- `get_quotes` reports the failure when every symbol failed already while
  it was looked up, as an ISIN does when Yahoo's search is down, instead
  of answering that none was found. An outage at that step ends the call
  at once, as it does when the quote itself cannot be loaded.
- `get_fund_data` answers a stock, an index, a currency or a coin with the
  reason that Yahoo carries fund data for funds and ETFs only, instead of
  sending the model to look up a symbol that was right. An unknown symbol
  keeps the advice to search.
- `get_shares` answers an ETF, a fund, an index or a coin with the reason
  that Yahoo keeps the series for single stocks only, as the other
  single-stock tools do, instead of sending the model to look the symbol
  up. Measured 2026-12-18 for SPY, VWCE.DE, VFIAX, BTC-USD and ^GSPC.
- A line another library logs with arguments that do not fit its
  placeholders goes to stderr as written. The filter that makes such lines
  printable formatted it unguarded, and logging hands a filter's error to
  the library that logged, so its own call failed.
- `get_history` refuses a `period` longer than 100 years with the usual
  "Invalid period" error, which now names that bound and `max`. `9999y`
  ended in "unexpected ValueError" inside yfinance, and a count beyond that
  came back empty and read as an unknown symbol. The description of
  `period` names the bound as well, so a model learns it before the call.
- Johannesburg (ZAc), Tel Aviv (ILA) and Kuwait (KWF) quote in a subunit
  as London does in pence, and the texts named GBp alone. The description
  of `get_quote`, the rules the data prompts end with, `asset_analysis`
  and `dividend_calendar` now name all four: GBp, ZAc and ILA are
  hundredths of GBP, ZAR and ILS, KWF thousandths of KWD, and the market
  cap beside such a price is in the main unit. Measured 2026-12-18 for
  VOD.L, NPN.JO, TEVA.TA and NBK.KW.
- The server's instructions and the rules the data prompts end with no
  longer say that every figure is in the instrument's own currency. A
  market cap beside a price in a subunit is in the main unit, and the
  statement figures are in `financialCurrency` of `get_company_info`, and
  both texts now say so.
- An HTTP error status from Yahoo, such as a refused session key (401) or
  503, no longer reads as an unknown symbol or as an instrument without
  such data. yfinance swallows the status at its quote endpoints, and 13
  of the 18 tools that take a symbol answered "no data found" or "single
  stocks only" for a correct symbol. Every empty answer now asks Yahoo's
  quote endpoint once more before it stands, which raises the status, and
  the error names it ("Yahoo answered HTTP 401."). It costs one request on
  an empty answer, and one per `get_quotes` call.

## [0.15.0] - 2026-12-17

A minor release, because a tool schema changes: the `key` of
`get_sector`, `get_industry` and `get_market` carries `maxLength: 64`. A
longer key was refused before as well, by the server, now the schema says
so first. The rest comes from two reviews of the code. An outage, a
network error or the page Yahoo serves while it is down, is reported as
one rather than as an unknown symbol or a stock that never paid. Every
tool call asks Yahoo anew instead of answering from what yfinance
remembered, and a refused prompt request no longer writes its input to
the log. The `sse` transport stays, deprecated, for as long as the MCP
SDK serves it. The container image and the pinned Claude Desktop
extension catch up with `uvicorn` 0.58.0, `opentelemetry-api` 1.46.2 and
`python-multipart` 0.0.36. No dependency range moves, and the Python
versions stay as they were.

### Changed

- `uv.lock` moves ruff to 0.17.8 (was 0.17.7), a development tool that
  reaches nobody who installs the project. Its release changes rule
  categories in preview mode, which this project does not use, and the
  lint and format checks find nothing new.
- Lock refresh: `uvicorn` 0.58.0 (was 0.57.0), under `mcp`, which both
  HTTP transports answer through. The release makes `--http auto` and
  `--loop auto` prefer `zttp` and `zuvloop` when those are installed.
  Neither is in the lock, so both stay on `h11` and `asyncio` as before.
  It reaches the container image and the pinned Claude Desktop bundle. An
  index installation resolves it on its own.
- `uv.lock` moves three packages of the development group only, so they
  reach nobody who installs the project. mypy 2.5.0 (was 2.4.1) infers
  generic types more precisely and still finds no issue in `src`.
  `markdown-it-py` 4.4.0 (was 4.3.0), under `rich` and `typer`, fixes
  exponential and quadratic parsing paths on crafted input. typer 0.29.4
  (was 0.29.3), which only `mcp[cli]` pulls in, changes its documentation
  and its own build, nothing the `mcp` command line uses.
- Lock refresh: `opentelemetry-api` 1.46.2 (was 1.46.1), under `mcp`,
  which reads the trace context from the `_meta` of every request. It
  stops scanning a `baggage` entry past 65536 characters and logs that
  warning once, where 1.46.1 still parsed part of it. The server reads no
  baggage, so a request answers as before. `python-multipart` 0.0.36 (was
  0.0.34), under `mcp`, scans adversarial form bodies in C, applies its
  field limits to multipart forms, rejects CR and LF in a boundary and
  strips repeated Windows drive prefixes from an uploaded file name. Only
  the SDK's OAuth handlers parse forms, and this server runs none, so no
  request reaches it. Both reach the container image and the pinned
  Claude Desktop bundle. An index installation resolves them on its own.
- The container image is built with uv 0.13.17 (was 0.13.15), pinned by
  its index digest. 0.13.16 writes the PEP 838 `python-version` field to
  `pyvenv.cfg`, which reaches the image's `/opt/venv` as one more line that
  nothing in the server reads. 0.13.17 adds a choice of TLS root stores,
  follows PEP 832 `.venv` redirect files and stops installations from
  changing cached files through links, none of which this build touches.
  uv only installs the packages in the build stage and is not in the image
  that runs.
- A `YF_MCP_CACHE_TTL_<NAME>` whose name is no cached kind of data, such
  as `YF_MCP_CACHE_TTL_QUOT`, is named in a warning at the start. It was
  dropped without a trace, while the same name given to `--cache-ttl`
  stops the start, as it still does.
- `--help` names the port's range and says that any other value stops an
  HTTP start, as the README already did.
- **Tool schema:** the `key` of `get_sector`, `get_industry` and
  `get_market` carries `maxLength: 64`. A client now sees the bound before
  the call, as it does for a symbol and a search query, and a longer key is
  refused by the schema instead of by the server. No real key comes near
  it: the longest has 37 characters.

### Fixed

- **An outage no longer reads as an unknown symbol in `get_history`, or as
  a stock that never paid in `get_dividends`.** yfinance answers a failed
  request there with nothing rather than an error. `get_history` then sent
  the model to the search tool for a ticker that was right, and
  `get_dividends` answered with two empty lists, which the result cache kept
  for six hours. `server_status` said Yahoo was reachable, and a timeout
  made the smoke run raise a false alarm. An empty answer now asks Yahoo
  once more before it stands, and an outage is reported as one, "Yahoo
  could not be reached". It costs a request on an empty answer only.
- The same goes for `get_shares`, whose outage read as an unknown symbol,
  and `get_financials`, whose outage read as a fund or ETF without
  statements.
- **Yahoo's own outage is reported as one.** While Yahoo is down its
  servers answer with an HTML page ("Will be right back") instead of data.
  `get_history`, `get_shares`, `get_financials` and `get_quote` read it as
  an unknown symbol, `get_dividends` as a stock that never paid, which the
  result cache kept for six hours, `get_quotes` listed every symbol as not
  found, and eleven other tools answered "unexpected JSONDecodeError" and
  wrote a traceback to the log. All of them now answer "Yahoo answered with
  a page instead of data and may be down", without the page's text, and
  `server_status` says Yahoo was not reached. The smoke run ends with 3 on
  that page, as on a timeout.
- **Every tool call asks Yahoo anew.** yfinance remembers up to 64 of
  Yahoo's answers for as long as the process runs, with no expiry, so a
  second `get_market` answered with the prices and the trading status of
  the first, and a repeated `search`, `get_financials`, `get_shares` or
  `get_earnings` did not ask Yahoo either. Under stdio the process lives as
  long as the client. That memory is now cleared before every tool call.
  The result cache (`--cache`), with its lifetime per kind of data, is the
  way to save the repeat.
- A financial statement with a missing period among its column dates no
  longer ends `get_financials` in "Error executing tool" without a reason.
  The period becomes the key `"None"`, as any other column that is no
  date. Not seen in Yahoo's data so far, found by reading the code.
- **A `YF_MCP_PORT` that is no number stops an HTTP start,** as one
  outside 1 to 65535 already did, with a message naming the variable. It
  fell back to 8000 with a warning, while the container image's
  healthcheck, which reads the same variable, failed for good. Under stdio
  it is still only recorded.
- **`asset_analysis` asks for a coin's year in weekly bars.** A
  cryptocurrency trades every day, so a year of daily bars is about 366
  rows, and the cap of 250 cut about four months, which the text called "a
  day or two" and the drawdown of the year then missed. The sentence on the
  cut speaks of stocks and funds only now. A changed prompt text, no
  changed argument. The Claude Desktop bundles carry the new text.
- A list of one missing value, as a calendar's `[None]`, stays a list of
  one `null` instead of collapsing into `null`, a one-element array stays a
  list rather than its element, and a numpy `datetime64` becomes an ISO
  date rather than a count of nanoseconds. The live smoke run answers in
  the same shape as before.
- The warning a start on the deprecated `sse` transport writes names the
  path clients reach streamable-http on: the one set with `--path` or
  `YF_MCP_PATH`, which carries over, and `/mcp` only without one.

### Security

- **A refused prompt request no longer writes its input to the log.** For
  an unknown prompt, or a misnamed or undeclared argument, the SDK logged
  its error with a traceback, the name as the client sent it and the values
  of every argument included, so the share counts given to
  `dividend_calendar` could reach the log after all, and a name with a line
  break could forge a log line. The server answers such a request with a
  fixed `INVALID_PARAMS` error now, which carries none of the input and
  reaches no log. A client that relied on the SDK's text for a missing
  argument reads "Unknown prompt or invalid arguments" instead.
- **`--host localhost.` keeps the DNS-rebinding guard on.** The fully
  qualified spelling, with its trailing dot, counted as an exposed bind and
  turned the guard off, though it binds this machine only.
- **A loopback bind answers on its own address.** Bound to `127.0.0.2`
  or to `::1` written in full, the HTTP transports kept the rebinding
  guard on but allowed only `127.0.0.1`, `localhost` and `[::1]`, so every
  request to the address the server listens on got 421. So did every
  request to port 80, whose clients send the `Host` without a port. The
  guard allows the bound address and each name without a port now.
- **`get_industry` checks the shape of its key.** When yfinance lists no
  industry keys, the key went into the path of Yahoo's URL as it came, any
  length and any character. It is held to the characters Yahoo's keys use
  and 64 of them now, which the schema says as well (see Changed).
- The result cache names its entries with sha1 marked as not used for
  security, which it never was, so a Python built for FIPS mode does not
  refuse it. The names stay the same, a cache already on disk stays warm.
- Every checkout in CI and in the publish workflow leaves the job's token
  out of the repository's git configuration, as the bundle job and the
  freshness check already did. None of these jobs pushes, and a later step
  could otherwise read the token there. It reaches nobody who installs the
  project.

## [0.14.5] - 2026-12-15

A patch release that brings the container image and the pinned Claude
Desktop extension up to `urllib3` 2.8.1, which fixes four security
issues, `sse-starlette` 4.0.1 and `platformdirs` 4.15.1. An index
installation already resolves all three. No tool, prompt, parameter or
schema changes, no dependency range moves, and the Python versions stay
as they were.

### Changed

- Lock refresh: `platformdirs` 4.15.1 (was 4.14.10), under `yfinance`,
  which asks it for the cache folder only. The release changes how files
  are placed and found in a runtime folder, which yfinance does not use,
  and the cache folder stays where it was, `/home/appuser/.cache` in the
  container image. It reaches the container image and the pinned Claude
  Desktop bundle. An index installation resolves it on its own.
- Lock refresh: `urllib3` 2.8.1 (was 2.8.0), under `requests`, which
  `yfinance` installs. The release fixes four security issues: proxy
  headers disclosed through tunnels on a redirect, multi-member gzip and
  negative chunk sizes exhausting memory, and an endless loop in chunked
  Brotli. yfinance talks to Yahoo through `curl_cffi` and falls back to
  requests only when `YF_DISABLE_CURL_CFFI` is set, so the server reaches
  urllib3 in that case alone. It reaches the container image and the
  pinned Claude Desktop bundle. An index installation resolves it on its
  own.
- Lock refresh: `sse-starlette` 4.0.1 (was 3.8.0), a major, under `mcp`,
  which both HTTP transports answer through. 4.0.0 runs a stream's close
  handler only after the stream is cancelled, beside its cleanup, with a
  time limit, and a shutdown no longer cancels it. 4.0.1 changes only its
  own tests. The SDK passes no close handler, so a whole session over SSE
  and over streamable HTTP answers as before, and a stop with an open
  stream ends at once and logs no traceback. `mcp` sets no upper bound on
  it, so no range moves. It reaches the container image and the pinned
  Claude Desktop bundle. An index installation resolves it on its own.

## [0.14.4] - 2026-12-14

A patch release that deprecates the `sse` transport. It still serves as
before, and every start with it now warns that a later release removes
it, so an image pinned to `:0.14` and a `~=0.14.0` install see the
warning too. The container image and the pinned Claude Desktop
extension catch up with `sse-starlette` 3.8.0, `uvicorn` 0.57.0 and
`soupsieve` 4.1.5, which an index installation already resolves, and
the image is built with uv 0.13.15. No tool, prompt,
parameter or schema changes, no dependency range moves, and the Python
versions stay as they were.

### Added

- A test runs the server over HTTP behind the bearer guard and connects the
  SDK's own client on each protocol revision: pinned to 2026-07-28, which
  drops the initialize handshake and the session header, through the older
  handshake, and negotiating by itself. Each lists the same tools in the same
  order and calls one, a tool error's text arrives on the new revision, and
  without the token the guard answers 401. Every other test calls the server
  in process, so a change in how the SDK speaks a revision over HTTP now
  shows in the suite. It reaches nobody who installs the server.

### Changed

- Lock refresh: `sse-starlette` 3.8.0 (was 3.7.1), under `mcp`, which
  both HTTP transports answer through. 3.7.2 refuses an event ID that
  holds a NUL character, and the server keeps no event store, so it sends
  no event IDs. 3.8.0 closes the stream a response reads from once that
  response ends, on a normal end, a disconnect or a shutdown alike. The
  SDK opens a new stream for every response, so nothing it shares is
  closed: a whole session over SSE and over streamable HTTP answers as
  before, and a stop with an open stream ends at once and logs no
  traceback. `soupsieve` 4.1.5 (was 4.1.4), under `beautifulsoup4`, fixes
  CSS selectors, which yfinance does not use. Both reach the container
  image and the pinned Claude Desktop bundle. An index installation
  resolves them on its own.
- The container image is built with uv 0.13.15 (was 0.13.14), pinned by
  its index digest. Its release adds Python builds and fixes download
  caching and `uv publish`, none of which this build uses. uv only
  installs the packages in the build stage and is not in the image that
  runs, so it reaches the build, not the users of the image.
- Lock refresh: `uvicorn` 0.57.0 (was 0.56.0), under `mcp`, which serves
  both HTTP transports. It adds a lame duck phase before a graceful
  shutdown, off unless `--timeout-lame-duck` is set, and the server does
  not set it. A stop behaves as before, also with an SSE stream open. It
  reaches the container image. An index installation resolves it on its
  own, and the pinned Claude Desktop bundle speaks stdio, which does not
  load uvicorn.

### Deprecated

- The `sse` transport. The MCP specification replaced HTTP+SSE with
  Streamable HTTP in 2025 and lists it as deprecated since its 2026-07-28
  revision. `--transport sse` keeps working, and every start on it
  writes a warning to the log that names `streamable-http` on `/mcp` as the
  way off. A later release removes it. Clients that speak streamable-HTTP,
  n8n's MCP Client Tool node among them since it marks SSE as deprecated
  itself, connect to `/mcp` instead of `/sse`.

## [0.14.3] - 2026-12-12

A patch release that brings the container image and the pinned Claude
Desktop extension up to `idna` 3.22, which an index installation already
resolves, and builds the image with uv 0.13.14. No tool, prompt,
parameter or schema changes, no dependency range moves, and the Python
versions stay as they were.

### Changed

- Lock refresh: `idna` 3.22 (was 3.21), under `anyio`, `httpx2` and
  `requests`, which applies the Bidi rule to every label of a domain name
  with a right-to-left label. It reaches the container image and the
  pinned Claude Desktop bundle. An index installation resolves it on its
  own.
- For development only: `ruff` 0.17.7 (was 0.17.6), bug fixes in rules
  this project does not trip. It reaches nobody who installs the package.
- The container image is built with uv 0.13.14 (was 0.13.13), whose
  release changes nothing in how this project is built. The `Dockerfile`
  pins the index of `python:3.15-slim` from 2026-12-11, in which only the
  riscv64 image moved, to Python 3.15.3. The amd64 and arm64 images the
  project publishes are the same as before.

## [0.14.2] - 2026-12-10

A patch release that brings the container image onto Python 3.15.3, whose
release fixes security issues, with OpenSSL 3.5.10 and Debian's current
glibc. The image and the pinned Claude Desktop extension also take
`curl_cffi` 0.17.1 and `uvicorn` 0.56.0, which an index installation
already resolves. No tool, prompt, parameter or schema changes, no
dependency range moves, and the Python versions stay as they were.

### Changed

- `tests/smoke.py` exits with 3, "no verdict", when Yahoo does not answer
  in time, as it does on a rate limit. A timeout ended the run with 1
  before, so the daily freshness check opened its alarm issue after the
  0.14.1 release for one call to the screener that Yahoo left unanswered
  for 30 seconds, and closed it again on the next run. A refused
  connection or a broken TLS handshake still ends the run with 1, since a
  new version can cause them. It reaches nobody who installs the server.
- Lock refresh of three transitive packages: `uvicorn` 0.56.0 (was
  0.55.0), and `httpx2` and `httpcore2` 2.18.1 (were 2.18.0). The uvicorn
  release adds a limit on the age of a connection, which is off by default
  and which this server does not set. It reaches the container image and the
  pinned Claude Desktop bundle, which take what the lock says. An index
  installation resolves the same newest versions on its own. The HTTP
  transports answer as before, the access log still drops the query string,
  and a stop with an open SSE stream logs no traceback.
- Lock refresh: `curl_cffi` 0.17.1 (was 0.17.0), the library yfinance
  reaches Yahoo through. It builds in zlib 1.4 (was 1.3.1), zstd 1.6.0 (was
  1.5.7) and curl-impersonate 2.4.2 (was 2.3.1), and libcurl, BoringSSL and
  brotli stay as they were. Under yfinance also `platformdirs` 4.14.10 (was
  4.14.9) and `protobuf` 7.37.0 (was 7.36.2), the second used only by
  yfinance's live price stream, which this server never opens. It reaches
  the container image and the pinned Claude Desktop bundle. An index
  installation resolves the same versions on its own, since 0.17.1 lies
  inside the window on `curl_cffi`.
- Security, for the image: it runs on Python 3.15.3 (was 3.15.2), the
  current `python:3.15-slim`, with OpenSSL 3.5.10 (was 3.5.9), glibc
  2.41-12+deb13u6 (was deb13u5) and Debian's update of libzstd on Debian
  13.8. The Python release fixes security issues, among them the bundled
  libexpat, unbounded memory in asyncio TLS connections, and null bytes in
  `socket.getaddrinfo()`. Every platform of the index moved except riscv64.
  It reaches users of the container image only. An index installation runs
  on whatever Python its machine has.

## [0.14.1] - 2026-12-06

A patch release that draws the architecture diagram anew, light and
dark, and brings the container image and the pinned Claude Desktop
extension up to opentelemetry-api 1.46.1, which an index installation
already resolves. The image is built with uv 0.13.13. No tool, prompt,
parameter or schema changes, no dependency range moves, and the Python
versions stay as they were.

### Changed

- The architecture diagram of the README is drawn anew, in a light and a
  dark version that GitHub picks by the reader's colour scheme. It keeps
  its four stations, you, a chat app, this server and Yahoo Finance,
  shows beside them an agent that calls the server directly, and now
  names what the server offers today: the three transports, the
  24 read-only tools, the seven prompts and what comes back, compact
  JSON with row caps and an opt-in cache. Its source is the page
  `assets/architecture/architecture.html`, which
  `uv run assets/render_icon.py --diagram` renders with a headless
  browser, so a change is an edit of HTML and CSS. A test holds the
  numbers on the page to the server and each image to the page it was
  rendered from. The picture from before, `assets/architecture.png`, is
  removed. The README of a release up to 0.14.0 points at it, so its
  page on PyPI shows no diagram any more.
- `uv.lock` moves opentelemetry-api to 1.46.1 (was 1.45.3), under mcp.
  The minor stabilises the logs API and changes some of its signatures,
  while mcp uses only the trace API, through the no-op tracer since no
  OpenTelemetry SDK is installed. Tool calls, a prompt, an error and
  both HTTP transports answer as before, with the same warnings. It
  reaches users of the container image and of the pinned Claude Desktop
  extension, whose versions come from the lock. An index installation
  resolves it already.
- The `Dockerfile` builds with uv 0.13.13 (was 0.13.12), pinned by its
  index digest. uv only installs the packages in the build stage and is
  not in the image that runs, so the release reaches the build, not the
  users of the image.

## [0.14.0] - 2026-12-04

A minor release for the prompts. A seventh one, `event_calendar`, lists
the coming report and dividend dates of several stocks. `earnings_preview`
now also gives the time of day of the next report, the reaction of the
share price to past reports, the move the options price in and where
the price stands. Every older recipe was checked against live answers
and fixed where it misread the data. No tool, parameter or schema
changes, no dependency range moves, and the Python versions stay as
they were. `uv.lock` moves httpx2 and httpcore2 to 2.18.0. The new
prompt shows in the auto-update extension after a restart and in the
pinned one with its new download.

### Added

- A seventh prompt, `event_calendar`, lists the coming report and dividend
  dates of several stocks in one table sorted by date, over a horizon of
  90 days unless another is given. It calls `get_calendar` for each
  entry and `get_earnings` for a report within 14 days, whose time Yahoo
  gives in New York time for every listing and the recipe converts to the
  exchange's. It keeps a past ex-dividend date out of the table, names no
  dividend amount, since the calendar carries none, and puts an ETF, a
  fund, an index or a cryptocurrency under the entries without events
  rather than treating the error as a wrong symbol.

### Changed

- `earnings_preview` reports the time of day of the next report. Yahoo
  gives it in New York time for every listing, a European one included,
  so the recipe converts it to the exchange's time, says whether it falls
  before the open, during trading or after the close, and names it as
  Yahoo's, which is often a placeholder outside the US.
- `earnings_preview` measures how the share price reacted to each past
  report within a year of daily closes: from the last close before the
  report's day to the close of the session after it. The two sessions
  hold the reaction whether the report came before the open or after the
  close, so an unreliable time of day cannot move the figure. The recipe
  calls `get_history` for it, explains the `truncated` flag a year of
  daily bars always sets, and shows date, surprise and reaction per
  report in a small table.
- `earnings_preview` shows the move the options price in for a US
  listing: the last traded prices of the call and the put closest to the
  money at the first expiration after the report, added and divided by
  the share price. It calls `get_quote` and `get_options` for it, names
  the expiration and its distance from the report, quotes no bid, ask or
  implied volatility outside trading hours, when Yahoo gives them as
  zero, and draws no conclusion. A listing outside the US has no chain,
  and the recipe says so instead of switching to another listing.
- `earnings_preview` reports where the price stands before the report:
  the last price against its 50- and 200-day averages from `get_quote`
  and its change over the last 30 days. It ends by leaving scenarios and
  any expectation for the reaction to the person.
- `find_symbol` shows the currency of every listing. `search` gives
  none, so the recipe calls `get_quotes` once with all matches, adds a
  currency column to its table, marks a symbol without prices, and notes
  that a London listing can quote in pence or in US dollars under two
  symbols.
- `etf_profile` says whether a fund distributes. It calls
  `get_dividends` and reports the number and sum of the payments in the
  last 12 months and the trailing distribution yield, or, without a
  payment, that the fund accumulates or Yahoo has none.
- `dividend_calendar` asks for the currencies and the exchange rates with
  `get_quotes`, once for all positions and once for all rates, in calls
  of 50, instead of one `get_quote` per listing and per rate. For twenty
  positions that is about 42 calls instead of more than 60, further from
  Yahoo's rate limit. Symbols Yahoo does not know are named.
- `uv.lock` moves httpx2 and httpcore2 to 2.18.0 (was 2.17.1), under
  mcp. httpx2 caps a line read through `iter_lines` at 1 MiB and strips
  `Proxy-Authorization` on a redirect to another origin, and httpcore2
  makes its default SSL context on Linux as strict as Python's own. The
  server reaches Yahoo through curl_cffi, not through them, and both
  HTTP transports answer an SDK client as before. They reach users of
  the container image and of the pinned Claude Desktop extension, whose
  versions come from the lock. An index installation resolves them
  already.

### Fixed

- `earnings_preview` says which surprise to count and in which unit.
  `get_earnings` gives a quarter's surprise twice: as a fraction in the
  history, which follows the chosen `methodology`, and in percent in the
  calendar, on Yahoo's own basis. A model could read 0.0359 as 0.04% or
  mix both columns in one table. The recipe now counts beats and misses
  from the history, takes the dates from the calendar and never mixes
  the two.
- `find_symbol` searches an ISIN a second time by name. Yahoo answers an
  ISIN with one listing only, and not always the home one, so a person
  who asked for Xetra could be told there is none. The recipe now
  searches again with the full name of that match, keeps only the same
  instrument from what a name search returns, and says where another
  share class may carry another ISIN. The old reason for the limit of
  25, that an ISIN often has many listings, is gone.
- `asset_analysis` explains the `truncated` flag. A year of daily bars
  is 251 sessions against a cap of 250 rows, so every run set it and the
  text did not say it was expected. It also names where the 50- and
  200-day averages come from, `get_quote`.
- `asset_analysis` has a branch for every quote type. For a
  cryptocurrency it now calls `get_company_info` too, since `get_quote`
  leaves the market cap empty that the report's top line asks for. An
  index, a currency or a future had no branch at all and now gets the
  history alone, reported without a market cap or a valuation.
- `compare` names the unit of the dividend yield. `get_company_info`
  gives it in percent, 0.84 is 0.84%, while the fund figures of
  `get_fund_data` are fractions, so a model could report 84%. The recipe
  also says that an ETF or a fund has no market cap and the P/E of its
  holdings, and that a yield of 0 for a fund means no payment or none
  in Yahoo's data.
- `etf_profile` computes every missing return, not only the three- and
  five-year ones. European ETFs often lack the year to date too, so the
  recipe computes it from the last close of the previous year, along
  with one year and three and five years annualised, marks each as
  computed, and says when a fund is younger than the period. It also
  names a missing expense ratio, category average or total assets
  instead of leaving the gap unexplained.
- `event_calendar` no longer asks for the currency of the EPS estimate.
  `get_calendar` names none and the recipe calls no tool that would, so
  a model had to guess it. The text now says to add none.
- `earnings_preview` asks `get_earnings` for five rows, the coming report
  and the four before it. With the default of 12, about seven past
  reports lay before the year of daily closes, and the recipe had the
  model name each of them as one without a reaction.

## [0.13.12] - 2026-12-04

A patch release that brings the container image and the pinned Claude
Desktop extension up to the packages an index installation already
resolves: cryptography 51.0.1, idna 3.21, httpx2 and httpcore2 2.17.1.
No tool, prompt, parameter or schema changes, no dependency range moves,
and the Python versions stay as they were.

### Changed

- `uv.lock` moves httpx2 and httpcore2 to 2.17.1 (was 2.17.0), under mcp.
  httpcore2 no longer fails to import with `PYTHON_LAZY_IMPORTS=all` on
  Python 3.15, which the server does not set, and httpx2 only follows its
  version. They reach users of the container image and of the pinned
  Claude Desktop extension, whose versions come from the lock. An index
  installation resolves them already.
- `uv.lock` moves cryptography to 51.0.1 (was 51.0.0) under mcp, which
  repairs two regressions in Fernet that neither the SDK nor pyjwt uses,
  and idna to 3.21 (was 3.20) under anyio, requests and yfinance, which
  handles overlong input more carefully and needs Python 3.10 at least.
  The `requestState` token, both HTTP transports and the live check
  against Yahoo answer as before. They reach users of the container image
  and of the pinned Claude Desktop extension. An index installation
  resolves them already.
- CI and the release use `astral-sh/setup-uv` 10.4.2 (was 10.4.1), which
  respects `download-from-astral-mirror: false` for the version manifest
  too and knows the checksums of uv 0.13.12. The workflows here leave the
  mirror setting at its default. Nothing the package or the image holds
  changes.

## [0.13.11] - 2026-12-02

A patch release that brings the container image and the pinned Claude
Desktop extension up to the packages an index installation already
resolves: cryptography 51.0.0 with OpenSSL 4.1.1, pandas 3.1.2 and
httpx2 2.17.0 among them. The image is built with uv 0.13.12. No tool,
prompt, parameter or schema changes, no dependency range moves, and the
Python versions stay as they were.

### Changed

- `uv.lock` moves httpx2 and httpcore2 to 2.17.0 (was 2.16.2), under mcp.
  They reach users of the container image and of the pinned Claude Desktop
  extension, whose versions come from the lock. An index installation
  resolves them already. The server does not call them, only the SDK's
  HTTP client does. The release caches parsed URLs, bounds the path the
  cookie jar sees, honours the connection options with a proxy and stops
  an error when the event loop closes with streamed responses open. An
  SDK client over both HTTP transports and the live check against Yahoo
  answer as before.
- `uv.lock` moves cryptography to 51.0.0 (was 50.0.2), a major release
  under mcp. The SDK seals the `requestState` of a multi-round-trip call
  with it (AES-GCM under a key derived with HKDF-SHA256), which the server
  loads at its start. The breaking changes concern DSA, the `*_into`
  methods with overlapping buffers and the parsing of X.509 extensions,
  none of which the SDK uses, and its wheels now carry OpenSSL 4.1.1 (was
  4.0.3). A token sealed with a fixed key and nonce is byte for byte the
  same with both versions, and a tampered one is refused alike.
- `uv.lock` moves pandas to 3.1.2 (was 3.1.1), inside its patch window,
  with regression fixes in `read_csv`, `read_json`, `ewm`, sorting and
  plotting. The live check against Yahoo returns the same sections with
  the same fields and the same error output.
- `uv.lock` moves opentelemetry-api to 1.45.3 (was 1.45.2) under mcp, and
  soupsieve to 4.1.4 (was 4.1.3) under yfinance, which calls no CSS
  selector.
- These three entries reach users of the container image and of the
  pinned Claude Desktop extension, whose versions come from the lock. An
  index installation resolves them already.
- The `Dockerfile` builds with uv 0.13.12 (was 0.13.10). The two releases
  fix how credentials are matched to an index URL, the version of a
  wildcard requirement and the execute bit of files from a tar archive,
  none of which the build uses. Its newer managed Pythons with OpenSSL
  3.5.10 do not reach the image either, which takes Python from
  `python:3.15-slim`. It reaches users of the container image, which holds
  the same packages as before.
- CI and the release use `astral-sh/setup-uv` 10.4.1 (was 10.4.0), which
  only adds the checksums of uv 0.13.10 and 0.13.11. Nothing the package
  or the image holds changes.

## [0.13.10] - 2026-11-30

A patch release for the security fixes of lxml 6.2. Its patch window
rises to `~=6.2.1`, so every install takes them, and the container image
carries the patched libxml2 and libxslt. uvicorn 0.55.0 serves the HTTP
transports and logs a request path as the client sent it. No tool,
prompt, parameter or schema changes, and the Python versions stay as
they were.

### Changed

- `lxml` moves its patch window to `~=6.2.1` (was `~=6.1.3`), and `uv.lock`
  to 6.2.1. It reaches everyone who installs the package, the container
  image and both Claude Desktop extensions. lxml 6.2.0 fixes three
  vulnerabilities, GHSA-59qx-3jjv-x996, GHSA-23p9-v872-36p9 and
  GHSA-27mw-m39x-fm32, in `iterparse()`, the pull parsers, `xmlfile` and
  the SAX and target parsers, and its wheels carry patched libxml2 and
  libxslt. 6.2.1 completes the first fix and repairs two regressions of
  6.2.0. The server reaches lxml in one place, `get_earnings`, where
  yfinance hands Yahoo's earnings table to pandas' `read_html` and so to
  `lxml.html`. None of the fixed interfaces lies on that path, so the raise
  is a precaution for the parser underneath. The earnings dates read the
  same before and after.
- `uv.lock` moves uvicorn to 0.55.0 (was 0.54.0), which serves both HTTP
  transports. It reaches users of the package, the container image and the
  auto-update extension. Its request log now shows the path as the client
  sent it, `/one%2Ftwo` where it showed `/one/two`. The server still drops
  the query string from that line, and the request target can carry only
  visible ASCII, so no control character reaches the log. Keep-alive
  requests no longer wait about 40 ms under `--workers`, which this server
  does not use.
- `uv.lock` moves platformdirs to 4.14.9 (was 4.14.8), which yfinance uses
  for its cache folder. The release only changes the Android detection, so
  the folders on Windows, macOS and Linux stay where they were.
- `uv.lock` moves coverage to 7.18.0 (was 7.17.5) in the development group,
  under pytest-cov, so it reaches nobody who installs the project.
- The `Dockerfile` pins the index of `python:3.15-slim` from 2026-11-27
  23:08 UTC. Only its riscv64 image was rebuilt, amd64 and arm64 are byte
  for byte the same, so the published image does not change through it.
  Python stays 3.15.2 on Debian 13.8 with OpenSSL 3.5.9.

## [0.13.9] - 2026-11-27

A patch release. `server_status` tells a rate limit of Yahoo apart from
a Yahoo it could not reach, with a new `rate_limited` field. The
dividend calendar's examples name a distributing ETF, and the container
image is built with uv 0.13.10. No tool, prompt or parameter is added or
removed and no schema changes its shape. Only two descriptions change:
`server_status`'s `details` names the new field, and `positions` names the
other ETF. No dependency range or Python version moves.

### Added

- `server_status` with `details` reports `rate_limited` in its `upstream:`
  block, after `checked_seconds_ago`: `yes` when Yahoo answered the last
  request with a rate limit, `no` for any other ending, `unknown` before the
  first request. It never quotes Yahoo's text. An HTTP 429 that reaches the
  server past yfinance counts as a rate limit too.

### Changed

- The `dividend_calendar` prompt names a distributing ETF in its examples,
  IE00B3RBWM25 (was IE00B4L5Y983), in the `positions` description, the
  prompt text, the README and CONCEPT §7a. The old one accumulates and pays
  nothing, so a calendar built from the README's example showed it with
  no distributions in the data.
- `uv.lock` moves typer to 0.29.3 (was 0.29.2), which only `mcp[cli]` in
  the development group pulls in, so it reaches nobody who installs the
  project. The release fixes `allow_dash` with a `Path` annotation, which
  the `mcp` command line does not use.
- The `Dockerfile` builds with uv 0.13.10 (was 0.13.9). It fixes
  GHSA-vjvj-3m3f-fgmm, rated low: uv accepted a wheel or ZIP source
  archive whose two size records disagree, so it could install other
  content than pip from the same bytes. Using it takes a distribution an
  attacker controls, the image installs only what `uv.lock` pins from
  PyPI, and PyPI rejects such archives itself, the reason for the low
  rating. It reaches users of the container image. uv now
  also checks that the requirements in `uv.lock` match the locked
  versions, and the build passes that check.
- The `Dockerfile` pins the index of `python:3.15-slim` from 2026-11-27.
  Only its arm/v5, arm/v7, ppc64le and s390x images were rebuilt, amd64
  and arm64 are byte for byte the same, so the published image does not
  change. Python stays 3.15.2 on Debian 13.8 with OpenSSL 3.5.9.

### Fixed

- `server_status` reported a rate limit of Yahoo as `reachable: no`, and a
  model then said Yahoo was unreachable, although Yahoo had answered and only
  held the server off. A rate limit now reads `reachable: yes` with
  `rate_limited: yes`. `reachable: no` is left for a request that got no
  answer at all, such as a network error.

## [0.13.8] - 2026-11-24

A patch release. The container image is built on the newest
`python:3.15-slim`, the Debian 13.8 point release with OpenSSL 3.5.9 and
a new glibc. The package, the Claude Desktop extensions and the MCP
Registry entry change only in their version. No tool, prompt, parameter
or schema changes, and no dependency range or Python version moves.

### Changed

- `uv.lock` moves packaging to 26.4 (was 26.3) in the development group,
  under pytest, so it reaches nobody who installs the project. The release
  drops Python 3.9, adds marker and version range features and rejects a
  few malformed specifiers and requirement URLs.
- The `Dockerfile` pins the index of `python:3.15-slim` from 2026-11-24
  08:11 UTC, a rebuild of its amd64 and arm64 images on Debian 13.8 (was
  13.7). It brings OpenSSL 3.5.9 (was 3.5.7), glibc 2.41-12+deb13u5 (was
  deb13u4) and a zlib update from the point release. Python stays 3.15.2.
  It reaches users of the container image. The server's own fetches go
  through curl_cffi, which brings its own TLS library, so the new OpenSSL
  reaches Python's `ssl` module and not the requests to Yahoo.

## [0.13.7] - 2026-11-23

A patch release. Over `--transport sse`, stopping the server with a
stream still open no longer leaves a traceback in the log. sse-starlette
under mcp and charset-normalizer under yfinance take their newest
patches, so the pinned Claude Desktop extension and the container image,
which install from `uv.lock`, catch up with what an index installation
resolves already. No tool, prompt, parameter or schema changes, and no
dependency range or Python version moves.

### Fixed

- Over `--transport sse`, stopping the server with a stream still open,
  on Ctrl+C, a container stop or a restart, left a traceback in the log:
  `RuntimeError: Unexpected ASGI message 'http.response.start' sent, after
  response already completed.` The SDK's SSE endpoint answers a second
  time after its stream ends, and uvicorn refused that answer. The client
  saw its stream end cleanly either way. The SSE app now answers each
  request once, and the stop leaves no traceback. Streamable HTTP did not
  have the fault and is unchanged.

### Changed

- `uv.lock` moves sse-starlette to 3.7.1 (was 3.7.0), under mcp, which
  streams its answers over SSE and streamable HTTP with it. The release
  sends the closing part of a stream when the server's shutdown ends it.
  It reaches users of the container image and of the pinned Claude
  Desktop extension, whose versions come from the lock, and only the
  image serves HTTP. An index installation resolves it already.
- `uv.lock` moves charset-normalizer to 3.5.3 (was 3.5.2), under requests
  under yfinance. The release speeds up detection and fixes several
  misdetected encodings. yfinance fetches through curl_cffi and keeps
  requests as a fallback, so the server does not call it. It reaches the
  same installations as sse-starlette.
- `uv.lock` moves coverage to 7.17.5 (was 7.17.4) in the development
  group, under pytest-cov, so it reaches nobody who installs the project.

## [0.13.6] - 2026-11-21

A patch release. certifi under curl_cffi takes its newest list of
certificate authorities, so the pinned Claude Desktop extension and the
container image, which install from `uv.lock`, catch up with what an index
installation resolves already. No tool, prompt, parameter or schema
changes, and no dependency range or Python version moves.

### Changed

- `uv.lock` moves certifi to 2026.11.20 (was 2026.10.23), under curl_cffi
  and yfinance. It is the list of certificate authorities curl_cffi checks
  Yahoo's certificate against where Python names no CA file of its own, as
  on Windows. The release drops five roots, Buypass Class 2 and Class 3,
  Certigna Root CA and QuoVadis Root CA 1 G3 and 3 G3, and adds none. The
  seven hosts of Yahoo that yfinance names chain to DigiCert Global Root
  G2, which stays, and each still verifies against the new list. It
  reaches users of the pinned Claude Desktop extension and of the
  container image, whose versions come from the lock. An index
  installation resolves it already. In the image curl_cffi reads the
  system's list from the base image, so the image holds the new certifi
  without reading it. The image built from this lock starts read-only,
  reports healthy and answers a quote and a search, and the live check
  against Yahoo returns the same output and the same error output as
  before, on a day the markets are closed.
- `uv.lock` moves coverage to 7.17.4 (was 7.17.3) in the development
  group, under pytest-cov, so it reaches nobody who installs the project.
  The release fixes data lost in parallel and threaded runs and reads a
  configuration file that starts with a byte order mark. The suite
  measures 98.06 percent with either version.

## [0.13.5] - 2026-11-20

A patch release. platformdirs and soupsieve under yfinance take their
newest fixes, so the container image and the pinned Claude Desktop
extension, which install from `uv.lock`, catch up with what an index
installation resolves already. On PyPI the package now links its
documentation and its changelog. No tool, prompt, parameter or schema
changes, and no dependency range or Python version moves.

### Added

- The package names its documentation and its changelog among its links,
  so PyPI shows them beside the homepage, the repository and the issues.
- A pre-commit hook in `.githooks/`, enabled per clone with
  `git config core.hooksPath .githooks`, refuses a commit that would put an
  `.env`, a folder `secrets/`, the result cache, a key file or a line that
  looks like a credential into the history. Two invented tokens in the tests
  carry `pragma: allowlist secret`. It reaches only those who work on the
  repository, nothing in the package or the image changes. The README's
  development section says how to enable it.
- A test reads every file git tracks, so in CI as well, where the hook does
  not run, and fails on a credential in the forms the hook knows, an e-mail
  address on a domain not reserved for examples and a path of a machine or
  a user. The image's own user `appuser` and the README's placeholder path
  are no such path. Nothing in the repository was found.

### Changed

- Dependabot reads the production compose file as well. `caddy:2` there
  stays a tag without a digest, so `docker compose pull` keeps bringing
  Caddy's fixes within the major line, and a new line, such as `caddy:3`,
  now arrives as a proposal. Nothing in the package, the image or the
  compose files changes.
- `uv.lock` moves platformdirs to 4.14.8 (was 4.14.7), under yfinance,
  which finds its cache folder with it. The release checks the folders it
  creates on Unix more strictly, their parents and symlinks included, and
  corrects a few lookups for root and on Windows. yfinance asks for the
  path only and creates its folder itself. It reaches users of the
  container image and of the pinned Claude Desktop extension, whose
  versions come from the lock. An index installation resolves it already.
  In the built image the cache folder stays `/home/appuser/.cache`, the
  container starts read-only, reports healthy and answers a quote, and the
  live check against Yahoo returns the same sections with the same fields
  and the same error output as before.
- `uv.lock` moves ruff to 0.17.6 (was 0.17.5) in the development group, so
  it reaches nobody who installs the project. ruff finds and formats the
  same as before.
- `uv.lock` moves soupsieve to 4.1.3 (was 4.1.2), under `beautifulsoup4`
  and yfinance. The release removes more cases where a CSS selector took
  quadratic time, in `filter()`, in the `of-type` selectors and in
  `:lang()`. yfinance calls no CSS selector, so no call of this server
  takes that code. It reaches users of the container image and of the
  pinned Claude Desktop extension, whose versions come from the lock. An
  index installation resolves it already. The live check against Yahoo
  returns the same sections with the same fields and the same error output
  as before.
- CI and the release use `astral-sh/setup-uv` 10.4.0 (was 10.3.3). The
  release adds an input `require-checksums`, off unless asked for, knows
  the checksums of uv up to 0.13.9 and fixes two things the workflows here
  do not use, a partial version specifier and the Python cache on Windows.
  Nothing the package or the image holds changes.

## [0.13.4] - 2026-11-19

A patch release. soupsieve under yfinance and pydantic with pydantic-core
take their newest fixes, so the container image and the pinned Claude
Desktop extension, which install from `uv.lock`, catch up with what an
index installation resolves already. The specification moved into
`docs/`, and the README of this release links there. No tool, prompt,
parameter or schema changes, and no dependency range or Python version
moves.

### Changed

- `uv.lock` moves soupsieve to 4.1.2 (was 4.1.1), under `beautifulsoup4`
  and yfinance. The release removes several cases where matching a CSS
  selector took quadratic time, halves the memory of its caches and fixes
  `nth` selectors with very large values. yfinance calls no CSS selector,
  so no call of this server takes that code. It reaches users of the
  container image and of the pinned Claude Desktop extension, whose
  versions come from the lock. An index installation resolves it already.
  The live check against Yahoo returns the same sections with the same
  fields and the same error output as before.
- `uv.lock` moves on in the development group: typer 0.29.2 and
  annotated-doc 0.0.7, which both drop Python 3.10 and change nothing
  else. Both sit under `mcp[cli]` only, serve the `mcp` command line in
  development and reach nobody who installs the project. `mcp --help`
  prints the same text as before.
- `uv.lock` moves pydantic to 2.14.4 (was 2.14.3) and pydantic-core to
  2.50.5 (was 2.50.4), inside the patch window. pydantic builds every tool
  schema and checks every argument, here and in the MCP SDK. The release
  fixes memory use in its JSON parser, a few JSON schema details and its
  garbage collection tracking. The tool and prompt schemas a client lists
  are byte-identical before and after, and the live check against Yahoo
  returns the same sections with the same fields and the same error
  output. It reaches users of the container image and of the pinned
  Claude Desktop extension, an index installation resolves it already.
- `uv.lock` moves librt to 0.17.0 (was 0.16.0), the runtime library of
  mypy in the development group, which now names its own dependency on
  mypy_extensions. It reaches nobody who installs the project.
- The specification moved from `SPECS.md` into `docs/`, laid out like the
  other benethos-hub projects: `docs/CONCEPT.md` is the overview with the
  purpose and the scope, and `docs/concept/` holds one file per topic,
  each section under its old number. The release steps moved from
  `CLAUDE.md` to `docs/RELEASING.md`. The README links to the new places.
  `SPECS.md` is gone, so its links in the README of an earlier release,
  on PyPI and in the listings, lead nowhere. A new test checks that every
  link in the documents leads somewhere and that the concept's parts
  follow the rule.

## [0.13.3] - 2026-11-18

A patch release. platformdirs, below yfinance, takes its newest fixes, so
the container image and the pinned Claude Desktop extension, which install
from `uv.lock`, catch up with what an index installation resolves already,
and the image is built with the newest uv. No tool, prompt, parameter or
schema changes, and no direct dependency or Python version moves.

### Changed

- The container image is built with uv 0.13.9 (was 0.13.8). uv only
  installs the locked versions in the build stage and is not in the image
  itself. Its release writes environment markers in lock files more
  compactly and fixes bugs elsewhere, and it reads this project's `uv.lock`
  without a change. The built image runs the same versions as before,
  healthy and answering.
- `uv.lock` moves platformdirs to 4.14.7 (was 4.14.5), under yfinance,
  which finds its cache folder with it. The release fixes how a few unusual
  folder settings on Linux and Windows are read and makes the import
  faster. It reaches users of the container image and of the pinned Claude
  Desktop extension, whose versions come from the lock. An index
  installation resolves it already. yfinance's cache folder stays where it
  was, and the live check against Yahoo returns the same sections with the
  same fields and the same error output as before.

## [0.13.2] - 2026-11-17

A patch release. Five packages below the direct dependencies take their
newest fixes, so the container image and the pinned Claude Desktop
extension, which install from `uv.lock`, catch up with what an index
installation resolves already, and the SDK's HTTP client is held at WARNING
under its current name. No tool, prompt, parameter or schema changes, and no
direct dependency, Python or uv version moves.

### Fixed

- **The SDK's HTTP client is held at WARNING again.** The log pins a few
  chatty libraries at WARNING by name, and the list still named `httpx` and
  `httpcore`, which the mcp 2.x SDK replaced with `httpx2` and `httpcore2`.
  The old names are not installed, so the pin held nothing. Nothing leaked,
  since the root logger stays at WARNING and the server makes no request
  through that client, but the pin is there for the day something lowers the
  root. It names the new packages now, and a test fails on a pinned name no
  installed module logs under.

### Changed

- `uv.lock` moves on below the direct dependencies: httpx2 and httpcore2
  2.16.2 (under mcp), python-multipart 0.0.34 (under mcp), numpy 2.5.5
  (under pandas, 3.11 keeps 2.4.6) and soupsieve 4.1.1 (under yfinance).
  All are fixes, and they reach users of the container image and of the
  pinned Claude Desktop extension, whose versions come from the lock. An
  index installation resolves them already. The live check against Yahoo
  returns the same sections and fields as before.

## [0.13.1] - 2026-11-13

A patch release. Python 3.11.5 is the new floor, so the lock no longer holds
a soupsieve with a known hole, and the auto-update extension lists its
prompts when installing. No tool, prompt, parameter or schema changes. The
image is built with uv 0.13.8 and runs the same versions as 0.13.0.

### Security

- **Python 3.11.5 or later is required** (was 3.11). soupsieve 4.0 fixes
  GHSA-mmhr-3c5m-f64f (CVE-2026-126190), a selector match whose time grows
  polynomially with how deeply crafted HTML is nested. It needs Python
  3.11.5, so on 3.11.0 to 3.11.4 the lock fell back to soupsieve 2.10, which
  has the hole and no fix. yfinance only calls `find()` and never a CSS
  selector, so no call of this server reached that code, and the image and
  the pinned Claude Desktop extension ran soupsieve 4.1 already. The lock now
  holds 4.1 alone. On Python 3.11.0 to 3.11.4, pip stays at 0.13.0, and a
  newer 3.11 takes this release.

### Changed

- **The auto-update bundle declares its prompts again,** like the pinned
  one, so Claude Desktop lists them when installing it. 0.13.0 left them
  out of its manifest, and the install dialog showed none, although the
  "+" menu offers all six. Both flags stay set, so a later release's new or
  changed prompts are still taken unchecked. An extension installed from
  0.13.0 keeps working and needs nothing, the list only shows before
  installing.
- `uv.lock` moves on in the development group: ruff 0.17.5 and coverage
  7.17.3. Both only check this repository and reach nobody who installs the
  project. ruff finds and formats the same as before.
- The container image is built with uv 0.13.8 (was 0.13.7). uv only
  installs the locked versions in the build stage and is not in the image
  itself. Its release updates the Python builds uv manages, which the image
  does not use, and fixes bugs elsewhere. The built image runs the same
  versions as before, healthy and answering.

## [0.13.0] - 2026-11-11

> **Action needed for the auto-update extension.** Installed before 0.13.0,
> it lists the new prompts, but Claude Desktop refuses to attach them. Open
> the auto-update file of this release once to install it anew. The tools
> keep working either way, and later prompts and tools arrive with a
> restart. The pinned extension is a new download with every release
> anyway.

A minor release for six MCP prompts, recipes a person picks in the client
that chain the tools in a fixed order and spell out the traps of the data.
Among them an asset analysis with its own checks of the share count and the
analyst targets, and a dividend calendar that takes the share counts of a
portfolio. No tool, parameter or schema changes. The lock moves under
`beautifulsoup4` and in the development group, see below.

### Added

- **Six MCP prompts.** `asset_analysis`, `compare`, `earnings_preview`,
  `etf_profile`, `dividend_calendar` and `find_symbol` are recipes a person
  picks in the client, from the "+" menu in Claude Desktop or as a slash
  command in Claude Code. Each returns one message that names the tools to
  call, in which order, and the traps of the data to mind: an ETF has no
  statements or analysts, currencies are never converted, London prices are
  in pence, a WKN resolves nowhere. They gather and report data and give no
  recommendation. A prompt asks Yahoo nothing and writes no log line.
  - `asset_analysis` takes the checks of a careful analysis: the distance to
    every analyst target, the share count the market cap implies against
    the one in the last annual report, revenue, earnings and shares over
    several years, and price to sales where a loss leaves no P/E. An outlook
    and a case for or against stay out.
  - `dividend_calendar` also calculates: dividends per position and month,
    paid and forecast, converted to one currency by fixed rules. It takes
    the share counts as an argument, so they reach the server, but no tool,
    no request to Yahoo and no log line receives them.
  - They live in `prompts/`, a new unit that imports nothing of the package,
    each a subclass of the abstract `Prompt` in a module of its own name, as
    the tools sit in theirs. CLAUDE.md says how to add one.
    `tests/test_prompts.py` holds every tool and field a recipe names to
    what the server registers and returns, and the bundle manifest lists
    the prompts with their text.
  - Each prompt is a plain template: an optional argument stays empty
    rather than taking a default, and the text says what empty means, so the
    manifest's text with the arguments put in is what a client gets.
  - **The pinned bundle sets `prompts_generated` and `tools_generated`,**
    as the auto-update bundle does. Claude Desktop checks a declared prompt
    against the manifest's text and refuses one that differs. For an
    optional argument left empty in its form it keeps the placeholder in the
    text it expects, which no server text can match: the pinned 0.13.0
    bundle had `dividend_calendar` refused with `year` and `currency` empty
    (expected 3382 characters, got 3344). `prompts_generated` turns the
    check off, and with it set the same prompt was attached. The bundle
    still lists its prompts and tools for display, and its code ships with
    its manifest. Measured in Claude Desktop 5.1231.2, see SPECS §7a.
- **The README explains the prompts and how to try a checkout.** "Built-in
  prompts" says how to start one in Claude Desktop and Claude Code, that the
  model cannot start one itself, and how to write the positions of the
  dividend calendar. "Development" shows how to run the server from a clone
  in Claude Desktop or Claude Code, to see an unreleased change. SPECS §7a
  describes the prompts and §12 two measurements behind them: the share
  counts the tools return are one count, and Yahoo gives German stocks no
  dividend pay date.
- **One command writes the bundle manifest's tools and prompts.**
  `uv run python .github/publish/mcpb/sync_manifest.py` asks the server and
  writes both lists into `manifest.json`, every other field left as it is.
  `tests/test_mcpb.py` checks against the same code and names the command
  while the manifest differs, where it used to print a block to paste. The
  prompts are kept in one place, `prompts/`, and the manifest follows. This
  reaches only the development of the project.

### Changed

- **The auto-update bundle declares no prompts.** Its manifest stays at the
  release it was installed from while `uv tool run` starts the newest one,
  and Claude Desktop checks a declared prompt against the manifest's text
  and refuses an undeclared one unless `prompts_generated` is set (measured
  in Claude Desktop 5.1231.2). A later release with a changed or a new
  recipe would have been refused there. It now leaves the prompts out and
  sets `prompts_generated` and `tools_generated`, so Desktop takes what the
  server offers: new and changed prompts and new tools arrive with a restart.
  A tool left out of a manifest with `tools_generated` was measured to list
  and answer. The pinned bundle ships its manifest with its code, keeps both
  lists and sets both flags too, see above. An auto-update
  extension installed from an earlier release has neither, so Desktop lists
  the six prompts there but refuses to attach them until the extension is
  installed anew from this release.
- `uv.lock` moves to soupsieve 4.1 under `beautifulsoup4` and `yfinance`, and
  to typer 0.29.0 in the development group. soupsieve fixes selector parsing
  and matching and is now thread safe. yfinance calls no CSS selector, so no
  call of this server takes that code. It reaches the image and the pinned
  Claude Desktop extension with this release, an installation from the index
  has it already. A live smoke run returns the same 28 sections before and
  after. typer now validates through Pydantic and only serves the `mcp`
  command line in development, so it reaches nobody who installs the project.
- `uv.lock` moves on in the development group: typer 0.29.1, which adds
  Python 3.15, markdown-it-py 4.3.0, which fixes two parsing paths that took
  quadratic time on crafted input, and annotated-doc 0.0.6. All three sit
  under `mcp[cli]` only, serve the `mcp` command line in development and
  reach nobody who installs the project. `mcp --help` prints the same text
  with the same empty error output before and after.

## [0.12.3] - 2026-11-09

A patch release for what a model and a person read. Three tool descriptions
say when to use the tool and which one to take instead, `server_status` says
how long its answer holds, `get_financials` no longer sends an ETF to the
search tool, and both Claude Desktop bundles carry the server's title. The
listing on Glama is claimed. No tool, parameter or schema changes, and the
dependencies are those of 0.12.2.

### Added

- **`glama.json`** in the repository root names the maintainer, so the
  listing on Glama can be claimed for a repository that belongs to an
  organisation. Nothing changes for users of the package or the image.
- CI starts the image over stdio, without a network and without settings,
  and checks that `tools/list` returns every tool of the bundle manifest.
  That is how directories such as Glama list the tools, and the HTTP
  smoke test never took that way.
- The README shows Glama's card for the server under its badges, with
  the grades for license, tool definitions and maintenance. It links to
  the listing on Glama.

### Changed

- **`get_quote`, `get_financials` and `get_company_info` say when to use
  them and which tool to take instead.** `get_quote` points to
  `get_quotes` for several symbols and says that its price carries no
  timestamp. `get_financials` names `get_earnings`, `get_estimates` and
  `get_company_info` for EPS, forecasts and ratios, and `get_fund_data`
  for ETFs and funds, which have no statements. The first sentence of
  each description stays as it was.
- **`get_financials` no longer sends an ETF to the search tool.** Asked
  for SPY or another fund, it said no data was found and to look the
  symbol up, although the symbol was right. It now answers like
  `get_earnings` and the other tools Yahoo fills for single stocks only:
  an ETF, fund, index, currency or crypto is expected to have no
  statement, and the search tool is only for a doubtful symbol.
- **`server_status` says how long its answer holds.** Its description now
  tells the model that an answer holds for the moment it was given, and to
  call the tool again after a restart or an update rather than rely on an
  earlier answer. With the auto-update bundle, the version can change under
  a running chat.
- **Both Claude Desktop bundles carry the server's title.** Desktop lists
  them as "Unofficial Yahoo Finance MCP Server" and "Unofficial Yahoo
  Finance MCP Server (auto-update)", the title the server already gives
  itself, in place of "Yahoo Finance (unofficial)". The bundles' internal
  names stay, so an installed bundle updates as before.
- The `Dockerfile` pins the index of `python:3.15-slim` from 2026-11-07 23:08
  UTC. Only its riscv64 build changed: the amd64 and arm64 images the index
  points to are the ones pinned before. Nothing changes for users of the
  image, the pin names the current index again.
- A tool's description says when to use it and names the sibling to take
  instead, and a release checks that Glama lists the new version (CLAUDE.md,
  adding a tool and Releasing).

## [0.12.2] - 2026-11-07

A patch release for what ships pinned. The image and the pinned Claude Desktop
extension move to sse-starlette 3.7.0 and click 8.5.1, both under mcp, and the
image pins the current index of `python:3.15-slim`, whose amd64 and arm64 images
are the ones 0.12.1 shipped. An installation from the index had these versions
already. No tool, parameter or schema changes.

### Changed

- The `Dockerfile` pins the index of `python:3.15-slim` from 2026-11-05 14:10
  UTC. Only its ppc64le build changed: the amd64 and arm64 images the index
  points to are the ones pinned before, byte for byte, with Python 3.15.2,
  pip 26.2.2 and the Debian 13.7 packages. Nothing changes for users of the
  image, the pin names the current index again.
- `uv.lock` moves to sse-starlette 3.7.0 and click 8.5.1, both under mcp, and
  to typer 0.28.0 and ruff 0.17.4 in the development group. sse-starlette
  closes a response whose generator hangs in its cleanup after an interrupted
  send, with a limit of 30 seconds, and this server was checked on both HTTP
  transports through the SDK's client. The two under mcp reach the image and
  the pinned Claude Desktop extension with this release, an installation
  from the index has them already. The two development tools reach nobody who
  installs the project.
- The weekly CodeQL run starts on Monday at 05:00 UTC instead of 04:30, half an
  hour after the daily check, so the two do not fall together. It reaches nobody
  who installs the project.

## [0.12.1] - 2026-11-05

A patch release for what ships pinned. The image and the pinned Claude Desktop
extension move to pandas 3.1.1 and pydantic 2.14.3, and the image to the rebuild
of `python:3.15-slim` from 2026-11-05, on the same uv 0.13.7. An installation
from the index had these versions already. No tool, parameter or schema changes.
The rest is how this repository checks itself: CodeQL, hadolint and the daily
check through the organisation's workflows.

### Added

- CodeQL with the security and the quality queries, through the
  organisation's workflow: a `codeql` job in the CI on every push and pull
  request, and `codeql.yml` every Monday for the queries GitHub adds in
  between. It replaces GitHub's default setup, which ran the security queries
  alone. The findings are under Security, Code scanning, and never fail a
  check. A test holds every action that is not the organisation's to a
  commit SHA, offline and before any run.
- hadolint over the Dockerfile on every push and pull request, through the
  organisation's workflow, with `docker.io` and `ghcr.io` as the registries
  a `FROM` may pull from. Its findings go to Security, Code scanning, and
  the job stays green on them: what turns a pull request red on a new
  finding is the repository's code scanning threshold, the same for every
  scanner. Its first run found two things in the Dockerfile, both changed:
  `USER` names the id 10001 instead of the name, which a check for a non-root
  container can read, and the health check runs in exec form without a shell.
  The image behaves as before.

### Changed

- The daily check runs through the organisation's freshness workflow now, one
  run and two issues. The organisation's report keeps "Pinned versions have
  newer releases": every package `uv.lock` pins that has a newer release,
  within the patch windows and beyond them, the build backend, known
  vulnerabilities of the pinned versions, the images of the Dockerfile and the
  compose files, and the actions pinned by commit. The alarm "Newest
  dependency versions break the server" stays and has two sources now: the
  newest versions allowed, installed from the checkout with the tests and a
  live run against Yahoo as before, and new, the published release installed
  from PyPI into a fresh environment, the path the auto-update extension
  takes, with the same live run. The pins issue says under Checks which
  versions passed each day. The issue "Newer dependency versions are
  available" is gone, the pins report covers it. Nothing reaches an
  installation, it only shows the maintainer what is new in one place.
- The daily check also runs after each completed Publish run, for its `index`
  job: a release that does not install from PyPI stands in the alarm issue
  within minutes instead of at the next morning's run.
- Six small cleanups from CodeQL's first run, none of which changes what a
  tool answers: two deliberately empty `except` blocks are a
  `contextlib.suppress` now, two wrapped strings in the diagram script stand
  in parentheses, a test variable is set before the `try` that fills it, and
  a test reaches `smoke` one way instead of two.
- Lock refresh for the image: `pandas` 3.1.1, `soupsieve` 4.0.1 and
  `platformdirs` 4.14.5 under `yfinance`, `pydantic` 2.14.3 with
  `pydantic-core` 2.50.4 and `typing-inspection` 0.4.5, and for development
  only `coverage` 7.17.2. All of them are patches inside the windows, so an
  installation from the index already gets them. A live smoke run returns the
  same 28 sections before and after, and the tool schemas are the same byte
  for byte.
- The container image pins the rebuild of `python:3.15-slim` from 2026-11-05,
  still Python 3.15.2, with `apt` 3.0.4 and `tzdata` 2026f. It reaches users of
  the image alone.
- The README says that installing one Claude Desktop extension does not remove
  the other, so a switch means removing the old one by hand.

### Fixed

- The README said a break through a new dependency version shows up in this
  repository within a day. The daily check only sees failed tests, failed calls
  and empty answers, so it says now what the check catches and what it misses.

## [0.12.0] - 2026-11-04

A minor release, since a schema changed: `search` bounds the length of its query
and `methodology` describes one more case. The fix that matters most is
`get_earnings`, which answered with the oldest dates on Yahoo's page and dropped
the next one. Every release from here on also carries a Claude Desktop extension
that runs the newest release from PyPI, so a new release arrives with a restart
of Claude Desktop. The six main dependencies now stay inside a patch window, so a
minor of theirs waits until it was checked and released, and `server_status` with
`details` names the yfinance in use. The image's dependencies are those of 0.11.0
apart from platformdirs 4.14.4, on the same builds of uv 0.13.7 and
`python:3.15-slim`.

### Added

- A second Claude Desktop extension on every release,
  `benethos-yahoo-finance-mcp-auto-update.mcpb`. It runs the newest release
  on PyPI through `uv tool run`, so a new release arrives with a restart of
  Claude Desktop instead of a new download. uv checks for one at most every
  10 minutes, when the server starts, and takes the newest dependency
  versions the release allows, not the locked ones. A dependency can change
  under the same version number and make it crash or return wrong data with
  no error, and nothing rolls back on its own. The README says how and when
  it updates, and that the way out is the pinned extension of a release that
  worked. The pinned extension stays as it is.

### Changed

- `server_status` with `details` names the installed yfinance. It decides what
  the data looks like, and two installations of one server version can differ
  in it, most of all with the auto-update extension.
- The picture of how a question gets answered, in the README and SPECS, has
  a symbol per station, the project's icon on the server and the colours of
  the social preview. What it says stays the same.
- `mcp`, `yfinance`, `pandas`, `pydantic`, `lxml` and `curl_cffi` stay inside a
  patch window (`~=`), at the versions tested last. The auto-update extension
  and `uvx` install the newest versions allowed, so a patch reaches them by
  itself and a minor only once it was checked and released. Packages below
  those six still move on their own. `pandas`, `pydantic` and `curl_cffi` are
  direct dependencies now.
- `search` takes a `query` of at most 200 characters, like every other
  text argument it has a bound now.
- The build backend is pinned to an exact version, hatchling 1.33.0, so an
  image build or the first start of the pinned extension no longer takes
  whichever hatchling is newest. Its own dependencies still come from the
  index.
- The documents no longer call the bearer token required with the `https`
  profile, since nothing enforces it. They say to set it and what happens
  without one: Caddy still starts, and any request with an `Authorization`
  header reaches every tool. If you run that profile without a token, set one.
- A daily check runs the server on the newest versions it allows and reports in
  two issues in this repository: one when they break it, one listing what is
  new. This reaches no installation, it only tells the maintainer sooner.
- Dependabot proposes each of the six dependencies with a patch window on its
  own, as it did for `yfinance` and `mcp` before, since a minor of theirs is
  checked by hand. Its `versioning-strategy` is `increase-if-necessary`, so a
  proposal inside a window changes `uv.lock` alone and one past it moves the
  window as `~=` again, instead of widening it to a range over two minors.

### Fixed

- The HTTP transports believed an `X-Forwarded-For` header from a loopback
  peer, which is uvicorn's default. With the default bind, a local process
  could choose the address in the request log, an escape sequence included,
  and the request counted as HTTPS. The header is ignored now, as SPECS and
  the README always said. The compose setups were not affected.
- `get_earnings` answered with the oldest dates Yahoo's page holds and dropped
  the next one. yfinance returns a whole page of 25, 50 or 100 rows, newest
  first, and the server kept the end of it, so the default of 12 gave AAPL's
  dates from 2023 back to 2021. It keeps the newest now.
- An HTTP error from Yahoo read as `Yahoo could not be reached`, and
  `server_status` then said `reachable: no`, though Yahoo had answered. The
  error names the status now, and `server_status` says `reachable: yes`.
  `get_fund_data` answers a 404 as an unknown symbol, which is what it means
  on that route.
- `get_fund_data` answered with a hollow profile, kept in the cache for a
  day, when yfinance found nothing in Yahoo's answer. That is "not found" now,
  and not cached.
- The production compose file ignored `YF_MCP_LOG_LEVEL` in `.env`, a literal
  `INFO` stood in its place, though the README and `.env.example` say it works
  there. It takes the value from `.env` now.

## [0.11.0] - 2026-11-03

A minor release. yfinance 1.8.0 brings the symbol's own news back to
`get_news`, for markets outside the US too and up to 50 articles of it.
`get_estimates` and `get_earnings` gain an argument, the basis of earnings
per share, and `get_fund_data` adds what a fund costs, how large it is and
how it did. The image's dependencies are those of 0.10.2 apart from
yfinance 1.8.0, which no longer pulls `multitasking`, on the same builds of
uv 0.13.7 and `python:3.15-slim`.

### Added

- `get_estimates` and `get_earnings` take a `methodology` of `gaap` or
  `normalized`, the basis Yahoo counts earnings per share on. Yahoo picks
  one per company by default, GAAP for Amazon and Alphabet, normalized for
  Microsoft and SAP, and the two can differ a lot: Alphabet's EPS estimate
  for the year is 19.71 on GAAP and 15.50 normalized. Asking for one basis
  lets companies be compared alike. It applies to the earnings estimate,
  EPS trend and revisions and the earnings history. Revenue, growth and the
  earnings calendar have one basis only. Without it the answer is Yahoo's
  default, as before.
- `get_fund_data` answers with `key_figures`: the expense ratio and the
  category average beside it, the holdings turnover, the total assets, and
  the returns year to date and averaged over three and five years. Yahoo
  states some of these in percent and some as fractions, the answer gives
  every ratio and return as a fraction, 0.0007 for 0.07%. A figure Yahoo
  lacks is left out. US funds carry all of them, European ETFs mostly the
  expense ratio and the turnover. One more request to Yahoo per call.

### Changed

- yfinance 1.8.0, now the lowest version allowed. `get_news` gets the
  symbol's own news from Yahoo again, with a summary, also for symbols
  outside the US such as SAP.DE, NESN.SW or 7203.T, where the search found
  nothing. The search stays as the fallback. The EPS tables of
  `get_estimates` and the history of `get_earnings` carry a new
  `methodology` column, GAAP or normalized, which says how Yahoo counted
  the earnings. The `multitasking` package is no longer installed.
- `get_news` takes a `limit` of up to 50 articles, up from 10, which is
  what Yahoo's news route serves for most symbols with yfinance 1.8.0. The
  default stays at 10. The search fallback asks for 30 articles instead of
  20 before it keeps those tagged with the symbol.
- The descriptions of `get_quote` and `get_quotes` say that a
  cryptocurrency's market cap is null there and that `get_company_info` has
  it. Yahoo's quote data leaves it out for crypto, its profile carries it.
- The server no longer hides the deprecation warnings raised inside
  yfinance. The filter was there for pandas 3.1's deprecation of `inplace`,
  which yfinance 1.7.0 tripped up to 14 times per call, and 1.8.0 no
  longer uses it.
- The README says why the Claude Desktop extension may not start on Windows
  with Smart App Control on: it blocks the copy of uv Claude Desktop
  downloads on a machine without uv, as it can block the launchers `uvx`
  writes. It points to the install from PyPI with pip, which needs neither.
- The README says that an entry made with `-s project` waits for each
  person's approval in Claude Code, and shows as pending approval in
  `claude mcp list` until then.
- Lock refresh, development only: `mypy-extensions` 1.2.0 (was 1.1.0)
  under mypy. It reaches neither the package nor the image.
- The README asks for the new things among the example prompts: EPS
  estimates of two companies on one basis, and what an ETF costs, how large
  it is and how it did.

## [0.10.2] - 2026-11-03

A patch release that finishes the `get_news` fix of 0.10.1, which still let
about one call in 25 fail. No tool, parameter or schema changes, and the
dependencies are those of 0.10.1.

### Fixed

- `get_news` still failed about one call in 25 with `Yahoo could not be
  reached (IncompleteRead)`, and `server_status` then reported Yahoo as
  unreachable. Yahoo's HTML 404 page on the ticker's news route sometimes
  arrives cut short. A network error on that route now counts as no
  articles from the ticker as well, and the search follows. When the
  network is really gone, the search fails too and the call reports it.

## [0.10.1] - 2026-11-03

A patch release for `get_news`, which failed for every symbol in 0.10.0
since Yahoo changed its 404 page. It also brings the image up to the
dependencies an installation through `uvx` or `pip` resolves already, and
builds it with uv 0.13.7 on the current build of `python:3.15-slim`. No
tool, parameter or schema changes.

### Fixed

- `get_news` answered every symbol with `Failed to load news ...: *** YAHOO!
  FINANCE IS CURRENTLY DOWN! ***` since early November 2026, although Yahoo
  was up. Yahoo's 404 on the ticker's news route became an HTML page, and
  yfinance 1.7.0 reads that page as an outage and raises, where it returned
  an empty list before. The error now counts as no articles from the ticker,
  and the search fallback delivers again. A rate limit still ends the call.

### Changed

- The README shows how to add the server to Claude Code with
  `claude mcp add`, over stdio with `uvx`, or by URL to a server already
  running over HTTP, plain on this machine or HTTPS with the bearer token.
- Lock refresh for the image, in two steps (#148, #150). Under `yfinance`:
  `python-dateutil` 4.0.0 (was 3.0.0) under `pandas`, which drops `six`
  from the lock, `soupsieve` 4.0 (was 3.0.4) under `beautifulsoup4`, whose
  breaking changes concern CSS selectors in `template` and `iframe`, which
  yfinance never calls, `platformdirs` 4.14.3 and `websockets` 17.4. Under
  `mcp`: `pydantic` 2.14.2, `pydantic-core` 2.50.2, `anyio` 4.16.0,
  `opentelemetry-api` 1.45.2 and `python-multipart` 0.0.33. For development
  only, `coverage` 7.17.1. An installation through `uvx` or `pip` resolves
  these already. A live smoke run returns the same 28 sections before and
  after each step, the tool schemas are byte for byte the same, and a tool
  answers over stdio and HTTP.
- The image builds with uv 0.13.7 (was 0.13.6) and on the current build of
  `python:3.15-slim`, rebuilt under the same tag with Debian's updates.
  Python stays 3.15.2. Only the image changes.

## [0.10.0] - 2026-10-29

A minor release for one new tool, `server_status`, which tells a person or
a model which version of the server runs, the version Claude Desktop does
not show. The `:0.9` image tag stays on 0.9.0, so an image pinned to it
needs the line moved to `:0.10` to get the tool. No existing tool,
parameter or schema changes.

### Added

- A tool `server_status` answers which version of the server runs, over
  which transport and since how long, the version a client such as Claude
  Desktop does not show. With `details: true` it adds whether the last
  request reached Yahoo and how many seconds ago. It never asks Yahoo
  itself, answers in plain text and writes no log line.

### Changed

- Lock refresh: `pytz` 2026.6 and `platformdirs` 4.14.0 under `yfinance`,
  and for development only `mypy` 2.4.1. A live smoke run returns the same
  28 sections before and after.
- CI and the release use `astral-sh/setup-uv` 10.3.3 (was 10.3.2), which
  reads uv's version list from Astral's mirror before GitHub. Nothing the
  package or the image holds changes.
- The README asks the new tool a question among the example prompts and
  names it next to `--version` as the third place the version shows.

## [0.9.0] - 2026-10-28

A minor release, because the container image now keeps its HTTP port's
DNS-rebinding guard on by itself: it sets the `Host` allow-list, so a
server behind a proxy whose host name is not on it answers HTTP 421 until
that name is added to `YF_MCP_ALLOWED_HOSTS` (see Changed). The `:0.8`
image tag stays on 0.8.8. The HTTPS profile of the production compose
file now takes its certificate from Caddy's own CA unless `.env` names
another source, answers on port 443 only, without a redirect from port 80,
and can move to another port on the host. The image also picks up two
security fixes, curl_cffi 0.17.0 with brotli 1.2.1 and Python 3.15.2. A
review of the whole code base fixes seven small bugs, among them a line
another library wrote to the log that a caller could use to forge a second
one. No tool, parameter or input schema changes.

### Changed

- The container image is built with uv 0.13.6 (was 0.13.2), and CI and the
  release use `astral-sh/setup-uv` 10.3.2 (was 10.3.0). Neither release
  changes how this project is built or what the image holds.
- A release takes every newer version on offer, image tags and actions
  included, rather than waiting for Dependabot to propose them
  (CLAUDE.md, Releasing).
- For development only: `ruff` 0.17.3 (was 0.17.1), bug fixes in rules this
  project does not trip, and `pytest` 9.2.0 (was 9.1.1), whose keyword-only
  `parametrize` arguments the tests already use. Neither reaches anybody
  who installs the package.
- Lock refresh for the image: `certifi` 2026.10.23 under `yfinance`, and
  under `mcp` `starlette` 1.10.0 and `sse-starlette` 3.6.0, the HTTP
  transport. starlette's behaviour changes (multidict equality, a
  deprecated form parser class) touch nothing this server or the SDK
  uses, and sse-starlette now closes a stream whose client went away and
  no longer streams on HEAD. All 23 tools answer over stdio and HTTP as
  before, and the Host allow-list still refuses a foreign host. An index
  installation resolves these versions already.
- Security, for the image: `curl_cffi` 0.17.0 (was 0.16.3), the HTTP
  client under `yfinance`. Its bundled libcurl now carries brotli 1.2.1,
  which fixes an out-of-bounds write in the decoder (GHSA-9v8h-qqgm-4m35)
  that a dependency audit cannot see, since the library is compiled in.
  The live smoke test returns the same sections and fields before and
  after. Also `platformdirs` 4.13.7 and `tzdata` 2026.6.
- Security, for the image: it runs on Python 3.15.2 (was 3.15.1), the
  current `python:3.15-slim`. The release fixes three security issues,
  among them CVE 2026-115557: `ssl` now refuses certificate chains that
  hold one of the compromised eMudhra intermediate keys.
- The container image sets the `Host` allow-list itself,
  `localhost:*,127.0.0.1:*,[::1]:*,benethos-yahoo-finance-mcp:*`, the
  value both compose files set. A bare `docker run` binds every interface,
  and without the list the DNS-rebinding guard was off. Running the image
  behind a proxy, or reaching it under any other name or address, now
  needs `YF_MCP_ALLOWED_HOSTS` set to include that name, or the request
  gets HTTP 421.
- The `docker run` examples in the README publish the port on
  `127.0.0.1` only, as the compose files do. They published it on every
  interface without a token, which the security notes advise against.
- For library use: `cache.configure` raises `ValueError` for a
  `Settings` with the cache enabled and no `cache_dir`, where it fell
  back to the default directory itself. `settings.load_settings` always
  fills it in, so the command line is not affected.
- The HTTPS profile of the production compose file takes its certificate
  from Caddy's own CA by default (`YAHOO_FINANCE_MCP_TLS=internal`), as
  `.env.example`, `compose.yaml` and the `Caddyfile` now say alike. It was
  `acme`, which needs the name in public DNS and the host reachable from
  the internet, and on a local network only kept asking Let's Encrypt in
  vain. A setup that relies on `acme` without naming it in `.env` sets
  `YAHOO_FINANCE_MCP_TLS=acme` now.
- Caddy in the HTTPS profile answers on port 443 only. Port 80 is no
  longer published and nothing redirects to HTTPS, so a client set up
  with `http://` fails at once instead of sending its bearer token in the
  clear before following the redirect. A public CA reaches Caddy on 443.
- `YAHOO_FINANCE_MCP_HTTPS_PORT` in `.env` moves Caddy to another port on
  the host when 443 is taken, and the domain goes into the allow-list with
  any port too, so `https://finance.lan:8443/mcp` is not answered with 421.
  With `acme` the router still has to forward 443 from outside.
- The README and the containers README describe the compose files as they
  are now: the port inside the container is fixed,
  `YAHOO_FINANCE_MCP_HTTPS_PORT` moves Caddy, Caddy answers on 443 only, and
  `.env` cannot set what `compose.yaml` fixes. The README also says that a
  symbol needs a letter or a digit, that a port out of range stops the
  start, and that other libraries' log lines are made printable.

### Fixed

- A line another library writes to the log is reduced to printable
  characters. Under `--transport sse` the SDK logged a rejected
  `session_id` from the query string as it came, so a caller who reached
  the port could forge a second log line or send an escape sequence to
  a terminal.
- A symbol made of marks alone, `.`, `..` or `-=^` say, is answered as
  not found without a request to Yahoo. The check let it through, though
  its comment said a `..` had no business in Yahoo's URLs.
- A cache TTL of 0 bypasses the cache for reading too, as the help for
  `--cache-ttl` says. A restart with `financials=0` to get fresh numbers
  still served an entry stored under the earlier TTL until it expired.
- `get_history` answers `end: null` when no `start` was given, since
  `end` is used only together with it. It echoed the unused value as
  if the range had applied.
- `get_history` and `get_shares` refuse a `start` after today with a
  message that says so. Yahoo answers such a range with no rows, which
  came back as an unknown symbol and sent the model to search for a
  ticker that was right.
- When `get_history` with daily or longer bars, or `get_shares`, finds no
  rows for a range with a `start`, the message names the range first and
  an unknown symbol second. The range may lie after the last data point
  of a symbol that exists.
- An allowed origin with a query, a fragment or a user name, such as
  `http://localhost:8000?x=1`, stops the start like one with a path. It
  was passed on as written, and since the SDK compares `Origin` exactly,
  every browser request got 403.
- Both compose files fix the port inside the container at 8000. A
  `YF_MCP_PORT` in `.env` moved the server away from the port that the
  mapping and Caddy forward to, so nothing reached it, while the health
  check still said healthy. The port on the host stays
  `YAHOO_FINANCE_MCP_PORT`.

## [0.8.8] - 2026-10-22

`get_news` returns articles again, now from Yahoo's search when the
symbol's own news is empty, and says which with a new field `source`.
The log stays free of the deprecation warnings pandas 3.1 raises in
yfinance's code. certifi moves past a known vulnerability, and the
lockfile and the image base are refreshed, the image now on Python
3.15.1. No tool, parameter or input schema changes.

### Changed

- Lock refresh: `pandas` 3.1.0 with `python-dateutil` 3.0.0 under
  `yfinance`, `httpx2` and `httpcore2` 2.16.0 under `mcp`, `soupsieve`
  3.0.4, `pycparser` 3.12, and for development only `coverage` 7.17.0,
  which no longer needs `tomli`. A live smoke run returns data in the
  same 28 sections before and after. pandas 3.1.0 deprecates the
  `inplace` keyword, which yfinance still uses. The warnings change no
  result, and the server keeps them off stderr (see Fixed).
- The container image pins the rebuild of `python:3.15-slim` from
  2026-10-21, new for amd64 and arm64 alike, with Python 3.15.1 (was
  3.15.0).
- Dependabot: every group names its packages with `patterns: ["*"]` rather
  than leaving it implied, and the comments say why `yfinance` and `mcp`
  each come alone and that the Dockerfile pins two images, python and uv.
  The grouping itself is unchanged.
- A manual run of the publish workflow on a branch other than `main` skips
  the CI gate and every job after it, instead of waiting five minutes for a
  CI run on `main` that does not exist and failing.
- The container image is built with uv 0.13.2 (was 0.13.1).

### Fixed

- `get_news` returns articles again. Since October 2026 Yahoo answers 404
  on the route behind yfinance's `Ticker.get_news`, which yfinance turns into
  an empty list (ranaroussi/yfinance#3004), so every call came back with
  `count: 0`. When the ticker has no articles, the tool now takes those
  that Yahoo's search tags with the symbol. They have no summary, and for
  most symbols outside the US there are none. A new field `source` says
  which of the two answered (`ticker` or `search`).
- The server's stderr no longer fills with pandas deprecation warnings
  from yfinance's code. pandas 3.1.0 deprecates `inplace`, which yfinance
  still uses (ranaroussi/yfinance#3009), and yfinance switches its
  deprecation warnings on, so a call printed up to 14 of them, three
  lines each, on every call. The server now drops deprecation warnings
  raised in yfinance's modules. Its own, and every other kind, still
  show. Used as a library, the package changes no warning filter.

### Security

- certifi 2026.10.19 in `uv.lock` and the image (was 2026.10.18), for
  PYSEC-2026-4320: emSign root certificates whose intermediate CAs had
  their private keys compromised.

## [0.8.7] - 2026-10-19

The lowest allowed versions of `mcp` and `lxml` rise past known
vulnerabilities, and the lockfile and the image base are refreshed. CI and
the release run through the shared workflows and actions of the
benethos-hub organisation, a release publishes nothing until its commit
has passed CI on `main`, and the README shows the measured coverage. No
tool, parameter or schema changes.

### Changed

- Lock refresh: `platformdirs` 4.13.5 and `certifi` 2026.10.18 under
  `yfinance`, `starlette` 1.9.0 and `httpx2` 2.14.0 with `httpcore2` 2.14.0
  under `mcp`, and for development only `ruff` 0.17.1, `pluggy` 1.7.0 under
  `pytest` and `ast-serialize` 0.13.1 under `mypy`. ruff finds nothing new,
  and a live smoke run returns the same sections as before the refresh.
  Starlette's case-insensitive host matching changes nothing here, the
  server's own Host allow-list already compares lower case. The release
  refresh adds `websockets` 17.3 under `yfinance`, which this server does
  not use for streaming, and a live smoke run returns the same sections
  before and after it.
- The container image pins the rebuild of `python:3.15-slim` from
  2026-10-16, new for amd64 and arm64 alike, with the Debian fixes since
  0.8.6. Python stays at 3.15.0.
- CI runs `lint`, `test` and `lowest-versions` through the reusable
  workflows the benethos-hub organisation keeps in `benethos-hub/.github`
  for its Python projects, as `brand` already did. The steps are the same
  as before. Two things are new: `lowest-versions` also audits the versions
  it tested, and a new `audit` job checks every version in `uv.lock`, for
  every platform and Python version, against PyPI and OSV. GitHub's
  dependency graph does not read `uv.lock`, so nothing covered those
  packages before except Dependabot's alerts. The checks are now named
  `lint / lint`, `test / Python 3.11` to `test / Python 3.15`,
  `lowest-versions / Python 3.11` and `audit / Dependency audit`, and the
  required checks on `main` follow. `fresh-install` and `docker` stay this
  project's own. `ci.yml` still names the tested Pythons, the one that
  measures coverage and the oldest one itself, rather than relying on the
  workflows' defaults, and `tests/test_packaging.py` keeps tying them to the
  classifiers, `requires-python` and the documentation.
- A release publishes nothing until the CI run of its commit on `main` has
  passed. The new first job of `publish.yml`, `ci-passed`, finds the run the
  push to `main` started for exactly that commit, waits for it while it is
  still going, and stops the release when it failed or when there is none,
  as for a commit that never went through a pull request into `main`. The
  PyPI upload, the image, the bundle and the registry entry all wait for it.
  A version on PyPI cannot be replaced, and until now only the release
  procedure made sure the tagged commit had been tested. The gate is the
  organisation's reusable `python-release-ci-passed` workflow, which also
  audits `uv.lock` once more, for a vulnerability that became known between
  the merge and the release.
- The coverage badge in the README is measured instead of written by hand.
  The `test / Python 3.15` run writes the percentage, and a new
  `coverage-badge` job publishes it as `coverage.json` on a `badges` branch
  on every push to `main`. It is not a required check, since a pull request
  does not run it. The badges at the top of the README follow the
  organisation's layout in three rows: status (CI, coverage, licence,
  Python versions), where to get it (PyPI, container image), and the
  sponsor links. The licence badge now reads the `LICENSE` file.
- The release uploads go through the organisation's publishing actions:
  `publish/pypi`, `publish/ghcr`, `publish/mcpb` and `publish/mcp-registry`.
  What a release publishes stays the same, under the same names and tags.
  The workflow file and the PyPI environment keep their names, so the
  Trusted Publisher on PyPI needs no change. Each action checks that the
  release tag is the version in its own file, the wheel, `pyproject.toml`,
  `manifest.json` or `server.json`, where one script used to check
  `pyproject.toml` for every job. The bundle is now also compared byte for
  byte with the staged tree after packing. A manual run of `publish.yml`
  gains a PyPI trial, `pypi-trial`, which builds and checks the package and
  asks PyPI whether it would take it, without uploading and without
  credentials. The image release reuses the layers the CI's arm64 build
  cached. `.github/scripts/tag_matches_version.py` and
  `.github/publish/mcp-registry/fill_bundle_checksum.py` are gone, and so
  are the pinned versions of `mcp-publisher` and the bundle packer, which
  the organisation now keeps for all its projects. The registry job is now
  named `mcp-registry`.

### Security

- The lowest allowed versions no longer carry known vulnerabilities: `mcp`
  starts at 2.2.0 instead of 2.0.0, for the runtime and for `mcp[cli]` in
  `dev`, and `lxml` at 6.1.0 instead of 5.0. In `mcp` before 2.2.0 a
  stateful Streamable HTTP server never reclaimed its sessions, so a client
  could exhaust its memory (GHSA-84m7-p3x7-pcfv), and this server offers
  that transport. `lxml` before 6.1.0 lets `iterparse()` and
  `ETCompatXMLParser()` read local files from untrusted XML
  (GHSA-vfmq-68hx-4jfw). This server only hands it Yahoo's HTML through
  yfinance, so the lxml raise is a precaution. The container image and
  every fresh install already had fixed versions, 2.3.0 and 6.1.3. Found by
  a vulnerability audit of the lowest versions, and the tests pass against
  them.

## [0.8.6] - 2026-10-14

The container image runs on Python 3.15, the version the project is
developed and tested on. A lock refresh and uv 0.13.1 come with it, and
the icon moves into a brand folder by the rules of the organisation. No
tool, parameter or schema changes.

### Changed

- The brand assets follow the rules of the benethos-hub organisation:
  `assets/brand/icon.svg`, and exported from it a 512×512 `icon.png` and a
  1280×640 `social-preview.png`. `assets/render_icon.py` reads the SVG there
  and writes both PNGs next to it, byte for byte the images from before. The
  README, the MCP Registry entry and the Claude Desktop bundle take the icon
  from the brand folder. CI runs the organisation's brand check as the job
  `brand`. `assets/icon.svg` and `assets/icon.png` stay, because the
  published registry entries up to 0.8.5 point at them. The old
  `assets/social-preview.png` is gone, nothing pointed at it.
- `brand / Brand assets` and `lowest-versions` are required checks on `main`
  now, so every CI job has to pass before a merge. A red `lowest-versions`
  run is fixed in the same pull request by raising the lower bound it names.
- Lock refresh: `starlette` 1.8.0 and `truststore` 0.10.5 under `mcp`,
  `soupsieve` 3.0.3 under `yfinance`, and `ast-serialize` 0.13.0 under
  `mypy`, which is a development tool only.
- The image builds with uv 0.13.1.
- The container image runs on Python 3.15, the version the project is
  developed on, now that a `python:3.15-slim` base exists. Every compiled
  runtime dependency ships wheels for 3.15 on amd64 and arm64, so nothing
  is built from source in the image.

## [0.8.5] - 2026-10-12

Tool results reach the model as compact JSON, and the tool listing is
a tenth smaller. The answers carry the same data, no tool, parameter or
error changes. The image catches up with a lock refresh, and the README's
table of contents follows one rule.

### Changed

- A tool result's text block is the compact JSON, not the SDK's dump indented
  by two spaces, which was two fifths larger for a 250-row history. The
  structured copy stays as it was. Tool descriptions mark names with single
  backticks instead of the RST double ones.
- The tool listing goes out without pydantic's `title` keys on every argument
  model and field, a tenth of its bytes that no client read.
- The server names the repository as its `websiteUrl` in the initialize
  handshake.
- The README's table of contents follows one rule: a line per section,
  its subsections indented under it. Before, a subsection sat next to its
  section, in a nested list or after a colon, depending on where it was.
  "When to enable it" under Caching had no line and has one now. A test
  holds the list to the headings, so the next new heading cannot be missed.
- Lock refresh, patch releases only: `pydantic` 2.14.1 and
  `pydantic-core` 2.50.1 under `mcp`, `numpy` 2.5.4 and `soupsieve` 3.0.2
  under `yfinance`, and `platformdirs` 4.13.0. `soupsieve` 3.0.2 needs
  Python 3.11.5 or newer, so the lockfile keeps 2.10 for 3.11.0 to 3.11.4.
  The tool schemas are byte-identical before and after, and a live smoke
  run returns data in every section, as it did before the refresh.

## [0.8.4] - 2026-10-10

The Claude Desktop bundle is listed in the MCP Registry next to PyPI and the
image, the README has a table of contents, and the repository a social
preview image. The image stays on Python 3.14 until a `python:3.15-slim`
base exists. No tool, parameter or schema changes.

### Added

- The README has a table of contents after the disclaimer. A test checks
  that every `#anchor` link in the README lands on a heading, with GitHub's
  anchor rules, so a renamed heading cannot leave a link that goes nowhere.
- `assets/social-preview.png`, 1280×640, the image a shared link to the
  repository shows: the icon, the name, what the server does and where it
  is published, with "Not affiliated with Yahoo". `assets/render_icon.py`
  renders it from `icon.svg` and a text template next to `icon.png`, so the
  two cannot drift apart. GitHub takes it by hand under Settings, General,
  Social preview.
- A diagram of how a question gets answered, `assets/architecture.png`:
  you ask an MCP client such as Claude, it calls a tool of this server,
  the server fetches from Yahoo Finance via yfinance, and the answer goes
  back the same way. The README shows it under "What it is for", SPECS §3
  above the sketch of the same path in the code. `assets/render_icon.py`
  draws it with the other two images.
- The MCP Registry entry lists the Claude Desktop bundle as a third
  package, by the download URL of the release's versioned `.mcpb`. The
  registry requires its SHA-256, which exists only once the release has
  built the bundle: the committed entry holds zeros, and the registry job,
  which now waits for the bundle job as well, downloads the attached file
  and writes the hash before publishing
  (`.github/publish/mcp-registry/fill_bundle_checksum.py`). Tests hold the
  URL to the package version and to the name the workflow uploads, and
  check that the script writes the hash only for that file and only once.
  Since the registry takes an entry whole or not at all, a refusal that
  outlasts the retries falls back to publishing without the bundle, so the
  version stays listed with PyPI and the image, and the job fails to show
  it.

### Changed

- Locked dependency refresh of one package, not a direct one: `soupsieve`
  3.0.1 under `yfinance`, a fix for a CSS selector `yfinance` does not use.
  The live smoke test gave every section the same output size before and
  after.

## [0.8.3] - 2026-10-10

Installs as a Claude Desktop extension. Each release now carries a `.mcpb`
bundle that Claude Desktop opens with a double click, without uv, Python or
a configuration file, and the README starts with it. The MCP Registry's
container entry starts the image hardened. The image stays on Python 3.14
until a `python:3.15-slim` base exists. No tool, parameter or schema
changes.

### Added

- A Claude Desktop bundle, `benethos-yahoo-finance-mcp-X.Y.Z.mcpb`, is
  attached to each release from this one on, and once more as
  `benethos-yahoo-finance-mcp.mcpb` for a download link that always
  reaches the newest release. It installs with a double click, without
  editing `claude_desktop_config.json`, shows the tools and the icon before
  installing, and runs the locked dependencies through uv. Claude Desktop
  provides uv and Python itself, nothing needs to be installed first.
  `.github/publish/mcpb/` holds its manifest, entry point and build script,
  and `tests/test_mcpb.py` keeps the manifest's version, metadata and tool
  list in step with the package.
- The README names the MCP Registry entry under "Other ways to install",
  live since 0.8.2, and says that VS Code's MCP list is GitHub's own
  selection, which a listing in the registry does not reach.

### Changed

- The README's installation opens with the Claude Desktop extension: the
  download link, open it, ask. The `uvx` route follows as "Claude Desktop
  with uv (manual config)", and "Compatible clients" names the extension
  as Claude Desktop's own way in.
- The MCP Registry's container entry starts the image hardened, as the
  production compose file does: `--read-only` with tmpfs mounts for `/tmp`
  and `yfinance`'s cache in the home directory, `--cap-drop ALL`,
  `no-new-privileges`, and `--no-healthcheck`, since the image's check
  probes an HTTP port a stdio container never opens. Run over stdio with
  these flags, the published 0.8.2 image listed its 23 tools and answered
  a live quote without a warning. A test keeps the mounts in step with the
  compose file.

## [0.8.2] - 2026-10-10

Listed in the MCP Registry, and Python 3.15 supported. Each release from
this one on is sent to the registry as
`io.github.benethos-hub/benethos-yahoo-finance-mcp`, pointing at the PyPI
package and the image. The project has an icon. The container image stays
on Python 3.14 until a `python:3.15-slim` base exists. No tool, parameter
or schema changes.

### Added

- Python 3.15 is supported: CI tests on 3.11-3.15 and the package lists
  3.15 among its classifiers. Every dependency installs from wheels on
  3.15.0, the suite and mypy pass, and the server answers live over stdio.
  The container image stays on Python 3.14.
- Checks in the test suite tie the supported Pythons together: the
  classifiers must name exactly the versions the CI matrix tests, coverage
  must run on the newest of them (the step with `--cov` on `==`, the other
  on `!=`), `requires-python` and the `lowest-versions` job must start at
  the oldest, and CLAUDE.md, README and SPECS must name the same range.
  Adding 3.15 meant editing each by hand, with nothing to say if one was
  left behind.
- The project has an icon, `assets/icon.svg`, shown next to the README's
  title. Its URL is absolute, since PyPI renders the README without the
  repository around it, and the README link check now reads the `src` of an
  `<img>` tag as well. `assets/icon.png`, 512×512, is the fallback for
  clients that show no SVG, rendered from it by `uv run
  assets/render_icon.py`.
- A release is listed in the MCP Registry as
  `io.github.benethos-hub/benethos-yahoo-finance-mcp`, with the PyPI
  package and the image. `.github/publish/mcp-registry/server.json` is the
  entry, and a third job in the publish workflow sends it once both packages are
  out, logged in with the workflow's OIDC token. The README carries the
  `mcp-name:` line and the image the `io.modelcontextprotocol.server.name`
  label the registry checks ownership by, and `tests/test_server_json.py`
  keeps the entry's versions, description and name in step with the
  package. The image entry starts the container with `--transport stdio`.

### Changed

- CI measures coverage on Python 3.15, in its `test (3.15)` job with the
  same 80% floor, instead of 3.14. The other versions run the suite
  without it.
- Locked dependency refresh of one package, not a direct one: `soupsieve`
  3.0 under `yfinance` (through `beautifulsoup4`). Its breaking changes
  concern CSS selectors, which `yfinance` does not use, and the live smoke
  test gave every section the same output size before and after.

### Fixed

- The PyPI job of the publish workflow asks for `contents: read` next to
  `id-token: write`. A job's permissions replace the workflow's, so it had
  no read access to the repository and its checkout worked only because the
  repository is public.

## [0.8.1] - 2026-10-10

Clearer tool descriptions and a refreshed build. Every tool now has a short
title for display, `screen` warns about preferred shares and points to the
right tools for the figures its rows leave out, and several descriptions
caught up with what the tools do today. The image is built with uv 0.13.0
on a refreshed lockfile. No tool, parameter or schema changes beyond the
descriptions and titles.

### Added

- Every tool has a short title, such as "Stock screener" for `screen` or
  "Price history" for `get_history`, which a client may show a person in
  place of the tool's name. The model still reads the name and description.

### Changed

- `screen` says that preferred shares are listings too (on US exchanges
  symbols like `JPM-PD`) and that their `pe_ratio` means nothing, since they
  carry the common stock's EPS and market cap. Its pointer to the figures
  behind the other filters was wrong: `get_company_info` adds only beta and
  forward P/E to what the rows already show, so it now names `get_holders`
  for the ownership shares and `get_financials` for the statements behind
  margins, growth and debt as well.
- Tool descriptions brought up to date. `search` no longer says an ISIN
  needs it first, since every tool takes one directly, and names the sector
  and industry it returns. `get_quotes` mentions its `truncated` flag,
  `get_sector` that its industry keys also work as `screen`'s `industry`
  filter, and `get_company_info` its forward P/E, P/B and the
  `resolved_symbol` it adds for an ISIN. The server instructions count
  `screen`'s `total` among the results that say they were cut.
- The container image is built with uv 0.13.0 (was 0.12.23). None of its
  breaking changes reach the build: the image's own Python 3.14 is used
  with downloads off, the build backend is hatchling, and the lockfile is
  accepted unchanged.
- CI measures coverage on Python 3.14 only, in its `test (3.14)` job with
  the same 80% floor. The jobs for 3.11-3.13 run the suite without it.
- The test suite's repository-wide sweep for version pins names the stale
  pins and their files right after a version bump. Before, it reported that
  it had checked nothing, and the list stayed hidden.
- Locked dependency refresh: `pydantic` 2.14.0 and `pydantic-core` 2.50.0
  under `mcp`. pydantic generates the tool schemas, and they are
  byte-identical before and after. A tool's error text still reaches the
  client over stdio, and a JSON `true` in a `screen` filter is still refused.
  A second refresh brings `pycparser` 3.11 (under `mcp` and `yfinance`
  through `cffi`) and, for development only, `ruff` 0.17.0, which finds
  nothing new.

## [0.8.0] - 2026-10-08

A stock screener and HTTPS for the container. `screen` finds stocks by
criteria such as dividend yield, P/E, region or sector, on readable aliases
and checked before Yahoo is asked. The production compose file can put Caddy
in front of the server for clients on other machines. yfinance 1.6.0 is now
the minimum, and the image is published under its new name only.

### Added

- **`screen`**, a stock screener. Filters such as
  `{"field": "dividend_yield", "op": "gt", "value": 3}` must all hold, on
  31 readable aliases (market cap, P/E, dividend yield, dividend growth
  years, return on equity, debt to equity, region, sector, industry and
  more) or any raw field of Yahoo's screener. Sorted by market cap unless
  told otherwise, up to 100 rows a page with `offset` for the next, each
  row with price, valuation and dividend figures, and `total` saying how
  many stocks match in all. A filter Yahoo would refuse is answered before
  the call with a message saying what to change, and an industry is
  accepted as `get_sector` names it. Cached for 10 minutes under `screen`
  when the cache is on. A JSON `true` as a value is refused rather than
  read as 1, and should yfinance ever drop the screener's field list, the
  server still starts and `screen` says it is unavailable.
- Two more release checks in the test suite. The changelog must open with
  `[Unreleased]` and then the current version with its date, and the two
  compare links at its foot must point at that version. Before, a version
  bump with the changelog still open passed every test. And the installed
  version must be the one in `pyproject.toml`, so a bump without `uv sync`
  says exactly that instead of calling the documentation stale.
- HTTPS for the production compose file. With `COMPOSE_PROFILES=https`,
  `YAHOO_FINANCE_MCP_DOMAIN` and the bearer token set in `.env`, Caddy starts
  in front of the server on ports 80 and 443, with a certificate from
  Let's Encrypt, from its own CA or from files under `secrets/tls/`
  (`YAHOO_FINANCE_MCP_TLS`). A request without an `Authorization` header
  gets 401 from Caddy, and the domain is added to the server's allowed
  hosts. The server's own port stays on `127.0.0.1`. The production folder
  now has three files, fetch the new `Caddyfile` along with the other two.

### Changed

- yfinance 1.6.0 or later is required, up from 1.4.1. Earlier versions do
  not know the screener field behind `dividend_yield`.
- Every release from 0.4.0 on is available under the new image name
  `ghcr.io/benethos-hub/benethos-yahoo-finance-mcp`. The releases up to 0.7.1,
  published under `ghcr.io/benethos-hub/yahoo-finance-mcp`, were copied over
  with the same digest, minor-line tags included. Nothing changed under the
  old name.

### Removed

- The image is no longer pushed under the old name
  `ghcr.io/benethos-hub/yahoo-finance-mcp`, as announced with 0.7.2. Its tags
  up to 0.7.2 stay where they are and get nothing new, `:0.7` and `:latest`
  there included. Switch to `ghcr.io/benethos-hub/benethos-yahoo-finance-mcp`,
  which holds every release from 0.4.0 on.

## [0.7.2] - 2026-10-08

A release for running the server in a container. No tool, schema or API
changes, apart from one fix in `get_options`. Everything for containers moves
to `containers/`, with a compose file for production and one for
development, both on a read-only root file system. The image now carries the
name of the PyPI distribution, `ghcr.io/benethos-hub/benethos-yahoo-finance-mcp`.
The old name gets the rest of the 0.7 line as well, and 0.8.0 is the first
release without it.

### Added

- A security policy, `SECURITY.md`: how to report a vulnerability privately
  through GitHub (now switched on for this repository), that fixes go into
  the latest minor line only, and what counts as a finding.

### Changed

- Everything for containers moves to `containers/`. The `Dockerfile` is now
  `containers/images/yahoo-finance-mcp/Dockerfile`, built from the repository
  root with `-f`. The compose file at the root, which switched between
  building and pulling by swapping commented lines, is gone. Instead there
  are two, each in a folder of its own. `containers/production/` pulls the
  published image at the version `YAHOO_FINANCE_MCP_VERSION` in `.env` names,
  required and without a default, and needs no clone.
  `containers/development/` builds from the checkout on `127.0.0.1:8001` under
  a project name of its own, so both can run side by side.
  `containers/README.md` says which is for what. **To move a running setup**,
  take `containers/production/`, copy your old `.env` beside it and add
  `YAHOO_FINANCE_MCP_VERSION`. The project name is the same, so the cache
  volume stays.
- Both compose files run the container on a read-only root file system, with
  a tmpfs for `/tmp` and one for `yfinance`'s cookie and time zone cache in
  the home directory. Without the second, `yfinance` silently does without
  that cache. The README shows the same flags for `docker run`.
- CI checks both compose files: valid, every port on the loopback address,
  read-only, development builds and production pulls the published image.
- Locked dependency refresh of six packages, none of them direct:
  `opentelemetry-api` 1.45.1 under `mcp`, `peewee` 4.5.3 and `platformdirs`
  4.12.4 under `yfinance`, and `typer`, `iniconfig` and `tomli` for
  development only. The tool schemas are byte-identical before and after,
  stdio, streamable-http and sse answer alike, and the live smoke test
  differed only in the live market prices.
- **The container image is now `ghcr.io/benethos-hub/benethos-yahoo-finance-mcp`**,
  the name of the PyPI distribution. Up to 0.7.1 it was named after the
  repository, `ghcr.io/benethos-hub/yahoo-finance-mcp`. The whole 0.7 line is
  pushed under the old name as well, the same image with the same digest, so
  `:0.7` and `:latest` there keep getting updates. **0.8.0 is the first
  release without the old name**, switch before then. The production compose
  file and the README use the new name.
- The PyPI job deploys to the GitHub environment
  `pypi-benethos-yahoo-finance-mcp` instead of `pypi`, so the Deployments list
  names what was deployed. The README's PyPI and container badges name the
  distribution and the image.
- The container image's base `python:3.14-slim` is pinned to its rebuild of
  2026-10-06, for amd64 and arm64 alike. Python stays 3.14.8, the rebuild
  brings the Debian packages underneath up to date.
- The build backend is bounded, `hatchling>=1.27,<2` instead of any version.
  It was the one part of the release pipeline that `uv build` resolved fresh
  and without a limit at publish time. The package builds with 1.27.0 and
  with the newest release.
- Internal tidying, nothing a client sees (tool schemas byte-identical, the
  three transports answer alike): `tickers.upstream` takes `not_found=` for
  exceptions that mean a symbol has no such data, which `get_fund_data` used
  to spell out by hand. `get_quote` and `get_quotes` share the step from
  `fast_info` to a quote row. `cache.DEFAULT_TTLS`, an alias nobody imported,
  is gone. The 250-row defaults name `MAX_ROWS`, the caps on the small period
  and summary tables have names of their own, `http_app` types its transport
  settings, and six docstrings in `yahoo/` are wrapped as paragraphs again.

### Fixed

- `get_options` reads `expiration` like every other date: a stray space is
  dropped, and a value that is no date (`2024-02-30`) gets "Invalid
  expiration ... expected a date as YYYY-MM-DD" before Yahoo is asked. Until
  now both answered "not available" with the list of dates.

## [0.7.1] - 2026-10-05

A maintenance release for the container image and the PyPI page. No tool,
schema or API changes. The image moves to Python 3.14.8 and `mcp` 2.3.0,
where an index installation got the newest `mcp` already, and the README
the PyPI page shows opens with what the server is for.

### Changed
- The container image is built on Python 3.14.8 (was 3.14.7) and uv 0.12.23
  (was 0.12.19). The uv image is now a build stage of its own, pinned to its
  patch release. Dependabot reads `FROM` lines only and proposes only tags of
  the precision already written, so the old `COPY --from=…uv:0.12` reference
  never produced a pull request.
- Locked dependency refresh of seven packages, none of them direct:
  `cryptography` 50.0.2 under `mcp`, `tzdata` 2026.5 and `websockets` 17.2
  under `yfinance`, `python-dotenv` for the `cli` extra, and `ruff`, `mypy`
  and `ast-serialize` for development only. The tool schemas are
  byte-identical before and after, stdio, streamable-http and sse answer
  alike, and the live smoke test returned the same data.
- **`mcp` 2.2.0 → 2.3.0**, kept out of the refresh above. The one change a
  client sees is that `initialize` no longer announces an empty
  `experimental` capability. The tool schemas are byte-identical, and the
  error text of a refused argument and a live quote arrive alike over all
  three transports.
- A second locked refresh of three packages, none of them direct:
  `platformdirs` 4.12.3 and `pytz` 2026.5 under `yfinance`, `rpds-py`
  2026.9.1 under `mcp`. Same checks, same result, and the smoke test
  differed only in the live market prices.
- The README opens with what the server is for. A new section right after
  the disclaimer names the purpose and the typical uses and holds the
  example prompts, and symbol resolution now follows the tool table it
  explains. The other sections are unchanged and keep their anchors.

## [0.7.0] - 2026-09-30

A review closed several security gaps, above all a DNS-rebinding guard that
Compose left off. The log follows written rules and has a new look,
`get_history` checks its arguments before asking Yahoo, the result cache
gets an entry limit, and many errors now name their real cause instead of
an unknown symbol. Underneath, the code is reorganised by subject. A client
sees the tools listed grouped by subject, a limit of 32 characters on
symbols, changed descriptions for `period`, `interval` and `end` and for
the six equity-only tools, and integer columns such as `Volume` as
integers again.

### Security
- `compose.yaml` sets `YF_MCP_ALLOWED_HOSTS` to the loopback names and its
  service name. The image binds `0.0.0.0`, and an exposed bind without an
  allow-list turns the DNS-rebinding guard off, while Compose publishes the
  port on the host's loopback: a web page whose domain an attacker points at
  127.0.0.1 could call every tool from a browser on that machine. The list
  was only a commented-out option.
- A symbol or key from the caller reached the log unfiltered. A line break
  in it forged a second line, an escape sequence reached the terminal, and
  nothing bounded its length. The line keeps printable characters only and
  cuts at 32.
- A symbol goes into the path of Yahoo's URLs, and a slash, a question mark
  or `..` went along unchecked. It now has at most 32 characters, which the
  schema says, and the shape Yahoo uses (letters, digits, `. - ^ = &`).
  Anything else is "not found" before yfinance is asked. 128 symbols from 25
  live searches all fit.
- A loopback bind was recognised by its exact spelling, and `YF_MCP_HOST` was
  not trimmed. `" 127.0.0.1"`, `LOCALHOST` or `127.0.0.2` counted as an
  exposed bind and turned the DNS-rebinding guard off. The decision is now
  made by address.
- The text of every exception inside a Yahoo call went to the model, a
  network error's full URL with Yahoo's crumb in it and a `KeyError` from
  code included. Only yfinance's own errors keep their text now. A network
  error is named by class, and anything unexpected by class too, with its
  traceback in the log.
- On Windows without `LOCALAPPDATA` the cache went to the system temp
  directory, which every user shares, so another user could leave a cache
  file there whose contents were served as tool results. It now goes under
  the home directory. Without a home directory either, the server refuses
  to start with the cache on and says to set `YF_MCP_CACHE_DIR`, instead of
  failing with a bare `RuntimeError`.
- yfinance logged an unknown symbol as up to four ERROR lines, one of them
  Yahoo's whole answer body, which no line of this server may carry. It is
  held at CRITICAL now, the tool's own line still says what failed.
- The Dockerfile's `# syntax=` line pulled a frontend image by a moving tag
  on every build, the one pull the digest pinning did not cover. Nothing
  needs it, and it is gone.

### Added
- The result cache keeps at most 10 000 entries, set with
  `--cache-max-entries` or `YF_MCP_CACHE_MAX_ENTRIES`. The TTLs bounded how
  long an entry lived, not how many there were, and over HTTP a caller
  decides how many distinct keys arrive within one TTL. Each sweep, the one
  at startup included, drops the oldest beyond the limit and gives the pages
  back to the file system, and the log says how many went. Oldest means
  written first, not closest to expiry, so a quote written a second ago is
  never pushed out by yesterday's financials.

### Fixed
- Publishing never compared the release tag with the package version. A tag
  `v0.7.0` on a commit that still said 0.6.1 would have had PyPI refuse the
  upload while the image job pushed `0.7.0`, `0.7` and `latest` with the old
  code. Both publish jobs now stop first when the two differ.
- A pre-release moved the `latest` image tag, and a manual run of the
  publish workflow pushed `edge` from whatever branch it was started on,
  although `edge` is documented as main's state. `latest` now follows full
  releases only, and a manual run builds from main only.
- Six tools describe themselves as empty for ETFs, funds and crypto, then
  answered a correct `SPY` with "No data found, use the search tool":
  `get_earnings`, `get_estimates`, `get_upgrades_downgrades`, `get_holders`,
  `get_insider_activity` and `get_calendar`. They now say that Yahoo keeps
  this data for single stocks only, as `get_options` and `get_sec_filings`
  already did for their cases, and their descriptions and the server
  instructions say an ETF gets that error instead of promising an empty
  answer.
- `get_quote` answered an unreachable Yahoo with "symbol not found": every
  field came back empty and that read as an unknown symbol. It now says
  Yahoo could not be reached. Measured with a dead proxy, an unknown symbol
  and a network failure differ in exactly that `ConnectionError`.
- `get_quotes` threw the whole batch away when looking up one ISIN failed
  in any way other than "not found", against its description. That symbol
  is now listed under `not_found`, and only a rate limit stops the batch.
- A valid sector, industry or market key with nothing from Yahoo answered
  "No data found for symbol 'technology'. Use the search tool". It now says
  Yahoo returned nothing for that key.
- Integer columns came back as floats whenever the frame also held floats,
  every history row's `Volume` as `56123400.0`. They stay integers now.
- The result cache kept a found-nothing answer that is a non-empty dict,
  `get_news` with `count: 0` say, for the whole TTL. A dict whose `count`
  is 0 now counts as empty, like an empty list.
- `--path mcp` without a leading slash passed the start line and then ended
  the server with an `AssertionError` from Starlette. It is a usage error
  now, from the flag and from `YF_MCP_PATH` alike.
- An allowed origin without a scheme left the derived host list empty while
  the guard stayed on, so every client got HTTP 421, and one with a final
  slash never matched, so every browser got 403. A final slash is dropped,
  and an origin without scheme or host stops the start with a message
  naming the expected form.
- Cache TTLs took `nan`, `inf` and negative values. `nan` made every write
  fail with an `IntegrityError`, `inf` never expired. A TTL is a finite
  number of seconds, 0 or more: from the environment anything else is
  reported and ignored, from `--cache-ttl` it is a usage error.
- A failed write to the cache file left its transaction open, holding the
  file's lock until the next write committed it along with its own. Every
  write now commits or rolls back on its own.
- The container's healthcheck reads the port from `YF_MCP_PORT`, while the
  Dockerfile suggested appending CLI flags. With `--port 9000` appended the
  container stayed unhealthy for good. The Dockerfile and the README now
  say to set the port through the variable.
- `get_history` and `get_shares` answered `end` before or on `start` with
  "No data found for symbol", the same wrong lead the argument checks were
  meant to remove. yfinance's `end` is exclusive, so a single day asked as
  the same date twice came back empty too, and the description did not say
  so. Both now require `end` after `start`, the error says why, and the
  `get_history` description calls `end` exclusive. `get_shares` also checks
  the date format first: a wrong one used to bring Python's `strptime` text
  to the model.
- A damaged or locked cache file stopped the server at startup with
  `DatabaseError: file is not a database`, although the cache is only an
  optimisation and a failing cache never fails a call. The server now logs a
  warning and runs without the cache.
- Ctrl+C printed a traceback that read as a crash. The shutdown itself was
  clean: uvicorn finishes and then raises the interrupt again on purpose, so
  the process ends as interrupted, and nothing caught it. The server now
  logs `Stopped by an interrupt` and exits with 130, stdio included.
- The server instructions said Yahoo resolves an ISIN server-side. It does
  so only in its search: asked for `US0378331005` on 2026-09-30, the search
  endpoint answered `AAPL`, while the quote, quoteSummary and chart
  endpoints answered with nothing or 404. yfinance's `Ticker` looks the ISIN
  up through that search and uses the ticker it finds. The instructions now
  say so, and so do the code comments, SPECS and the bug report template.
  The tool schemas are unchanged.
- `get_history` answered an unknown `period` or `interval` with "No data found
  for symbol", because Yahoo answers such a value with no rows, and the model
  went looking for a ticker that was right all along. Both are now checked
  before Yahoo is asked, and so are `start` and `end`, which must be real
  dates written `YYYY-MM-DD`. The error lists what is accepted. `interval`
  comes from a fixed set, which gained `4h`: Yahoo serves it, while `3h`,
  `2d` and `2wk` come back empty. `period` takes the listed values or any
  count of days, weeks, months or years, since `7mo`, `3y` and `2wk` answer
  with data and a strict list would have refused them. Both parameter
  descriptions are now built from the same constants as the check.
- Valid arguments can still find nothing: Yahoo keeps 1m bars for 8 days,
  2m to 90m for 60 and hourly bars for 730, measured on 2026-09-30, so `1m`
  over `1y` came back empty and was reported as an unknown symbol as well.
  No intraday rows now says how far back that interval reaches, and names the
  symbol only as the other possibility.

### Changed
- Locked dependency refresh of seven packages, none of them direct:
  `sse-starlette` 3.4 → 3.5, `pyjwt`, `peewee`, `platformdirs`,
  `charset-normalizer`, and `coverage` and `librt` for development only. The
  tool schemas are byte-identical before and after, stdio, streamable-http
  and sse answer alike, and the live smoke test returned the same data.
- The result cache's key carries the package version, so a release never
  serves a result shape from before it, and keeps the type of every value
  that is not text: `True` and `"true"` were one key. Existing cache entries
  are not read again and expire on their own.
- The cache waits at most half a second for another process holding its
  file, not five. The wait blocked every tool call, and past it the call
  runs without the cache as before.
- Compose drops every Linux capability and sets `no-new-privileges`. The
  server runs as a non-root user on a high port and needs none.
- Every CI and publish job has a `timeout-minutes`, well above what it
  takes today.
- Dependabot groups minor and patch updates per ecosystem into one pull
  request. Major updates still come alone, and so do `yfinance` and `mcp`,
  which need their own checks.
- `.dockerignore` keeps `dist`, `build`, coverage and tool caches and
  `.claude` out of the build context.
- The bearer token no longer appears in the `repr` of the settings.
- Every log line names its source short: `server`, `tools`, `yahoo`,
  `cache`, `uvicorn`, `http`, instead of the full logger name.
  `uvicorn.error` read as if something had failed while it is only
  uvicorn's server log, and shows as `uvicorn`. At a terminal the log comes
  in colour: the time dim, the level in colour, the source in cyan and a
  request as method, path, status and client. `NO_COLOR` turns the colours
  off. Every line, at a terminal or in a container log, pads the level and
  writes the time the same way, as ISO 8601
  `2026-09-30T13:19:02.840+02:00`: a `T` instead of the space, a point
  before the milliseconds instead of a comma, and the offset added. The time
  is local, which in a container is UTC unless `TZ` is set, now shown
  commented out in `compose.yaml` and `.env.example`.
- Every call builds its own `yf.Ticker`. They used to be shared for 60
  seconds, and the SDK runs the tools in worker threads, so two calls on one
  symbol could fill the same object's lazily loaded fields at once, which
  yfinance promises nothing about. Nothing was observed, and nothing in the
  answers or the schemas changes. Building one takes about 0.01 ms and no
  request, and an ISIN's lookup is kept by yfinance itself. A lock per
  symbol was the alternative and was dropped: it would have to be held for
  the whole use of the object, so in all eighteen functions that build one
  or through a symbol argument to `upstream()`, and it would have made calls
  on one symbol wait for each other.
- The log follows written rules. Every tool call leaves one line: an INFO
  with the tool, its symbol or key, how many rows came back, whether the
  result was cut, how long it took and whether the result cache answered,
  or a WARNING naming the error's class. Before, a call left no line at all
  unless it failed, and then only the SDK's INFO line quoting the message
  written for the model. A Yahoo rate limit is now a WARNING of its own, and
  so are arguments a tool's schema refused, by field name.
  A line may carry a symbol or a key. It never carries the bearer token, a
  search query, a URL's query string, anything from Yahoo's answer or the
  text of an error. The SDK's `mcp` logger and `sse_starlette` are held at
  WARNING whatever the level: the first quoted every failed call's text at
  INFO, the second logged every tool result in full at DEBUG. yfinance,
  curl_cffi, urllib3, peewee, httpx and httpcore are held there too. The
  log level applies to this server's own lines and the request log only.
  Every other library stays at WARNING, where `--log-level DEBUG` used to
  open all of them, asyncio's line about its event loop included.
  uvicorn's request log goes to stderr with everything else instead of to
  stdout, without the query string. At INFO it shows only refused requests,
  status 400 and above, 401 and 421 included, with the address that tried.
  At DEBUG it shows every request.
  Logging is set up by the command line, no longer at import, and a server
  built by a program that imports the package leaves its logging alone. The
  SDK's Rich handler, which its constructor installs, is taken back.
- The compose file caps the log Docker keeps of the container at 5 files
  of 10 MB, the oldest dropped first. Before, the log grew for as long as
  the container ran, and uvicorn adds a line per request to it. The README
  says how to keep more, hand the log to `journald`, or set the same cap on
  a plain `docker run`.
- The result cache file shrinks after a sweep. SQLite reuses the pages a
  deletion frees but never hands them back on its own, so the file stayed
  at its largest size for good: 2000 expired entries purged left a 1.4 MB
  file holding nothing. `auto_vacuum` in its incremental mode gives the
  pages back after every sweep, at startup, every hundredth write and on
  `clear`. A file made by an earlier version is rewritten once when the
  server opens it, which takes a moment for a large one, and the log says
  so.
- An unusable `YF_MCP_TRANSPORT`, `YF_MCP_PORT` or `YF_MCP_LOG_LEVEL` is
  reported with a warning at startup, as an unusable `YF_MCP_CACHE_TTL_*`
  already was. The server still falls back to the default. Before, a typo
  such as `YF_MCP_TRANSPORT=streamable_http` started a stdio server that
  nobody could reach, and nothing said why.
- The console script now points at `benethos_yahoo_finance_mcp.cli:main`.
  The command line is unchanged. The configuration is resolved once, flag
  over environment over default, in the new `settings` module, and no module
  reads the environment on its own any more.
- `client.py` is now the `yahoo` package, one module per subject: quotes,
  company, analysts, ownership, options, funds and browse, with the `Ticker`
  construction and error mapping in `yahoo.tickers`. The functions are
  unchanged and importable from `benethos_yahoo_finance_mcp.yahoo`.
- The tools moved from `server.py` into the `tools` package, which mirrors
  `yahoo` module for module. Their names, parameters, descriptions and
  annotations were byte for byte the same at the move, and what this release
  changes in them is listed above. The order a client lists them in
  now follows the subjects: search and quotes first, then company data,
  analysts, ownership, options, funds and browsing by key. `search` stays
  first, and `get_calendar` and `get_shares` now sit with the other company
  tools, ahead of the analyst ones.

## [0.6.1] - 2026-09-27

A maintenance release for the container image and Compose. No tool, schema
or API changes.

### Added
- A `.env.example` and an optional `env_file: .env` in `compose.yaml`, so the
  bearer token no longer has to be written into the tracked `compose.yaml`.
  Copy the example to `.env` and set `YF_MCP_BEARER_TOKEN` there. Without a
  `.env` the service runs exactly as before. `.env` is now ignored by git and
  left out of the Docker build context. Only Compose reads the file, the
  server itself still takes its settings from the environment and the
  command line. The optional `env_file` needs Docker Compose 2.24 or newer.
  The ignore rules also keep a local `.env` and Claude Code's
  `.claude/settings.local.json` out of a locally built sdist, since hatchling
  packs every file `.gitignore` does not exclude. The published sdists were
  never affected, CI builds them from a clean checkout.

### Changed
- Locked `platformdirs` 4.11.14 → 4.12.0, the one package that had moved
  since 0.6.0. `yfinance` asks it where to keep its own cache of time zones,
  cookies and resolved ISINs. The paths are unchanged on Windows and, in the
  container, for root, for `appuser` and for an arbitrary UID, which Docker
  gives `HOME=/`. One thing does change: with no passwd entry **and** no
  `HOME` at all, 4.12.0 raises where 4.11.14 quietly returned the relative
  path `~/.cache`. `yfinance` asks at import time, so the server then stops
  at startup, before any tool could catch anything. The message says what to
  set, the traceback goes to stderr, and stdout stays clean. Docker and
  Kubernetes always set `HOME`, so reaching that takes removing it on
  purpose, and the README now says what to set if you do. A live smoke run
  before and after returned the same data in all 26 sections.

## [0.6.0] - 2026-09-25

A minor release rather than a patch, because several tools answer
differently now. `get_news` rejects a `limit` above 10, `get_options` returns
different strikes for a wide chain and carries a `truncated` flag, statement
columns and option rows have new keys, and `get_dividends` raises for a
symbol it used to answer with empty lists. A caller that stored or parsed
those shapes should look at the entries below.

### Added
- Every tool now carries the MCP annotations `readOnlyHint: true` and
  `openWorldHint: true`. The server only reads, and every tool asks Yahoo, but
  a client had no way to know either and had to treat each tool as one that
  might change something. A client that honours the hints can call them
  without a confirmation prompt. `destructiveHint` and `idempotentHint` are
  left out, since the spec gives them meaning only for tools that are not
  read-only. The tool list grows by about 1.4 KB.

### Changed
- `get_financials` names its period columns with a plain date,
  `2025-09-30`, where it used to print `2025-09-30 00:00:00`. The time was
  always midnight and said nothing, and every row repeats every column name.
- Locked dependency refresh of fourteen packages, none of them direct
  except the linter: `starlette` 1.6 → 1.7, `uvicorn` 0.53 → 0.54,
  `httpx2` and `httpcore2` 2.12 → 2.13, `pandas` 3.0.5 → 3.0.6, `urllib3`
  2.7 → 2.8, `pyjwt`, `protobuf`, `soupsieve`, `opentelemetry-api`, `idna`,
  `platformdirs`, `pytz` and `ruff` 0.16.8 → 0.16.9. `urllib3` 2.8.0 closes
  two high-severity advisories, an HTTPS proxy's TLS settings being
  overridden and an unbounded chunk-size line, which had no CVE at release
  and so no Dependabot alert. It sits under `yfinance`'s fallback through
  `requests`, not the `curl_cffi` path used by default, but it ships in the
  image. The packages sit under `mcp` and `yfinance`, so both got their
  checks: the tool schemas are byte-identical, stdio stays clean, a tool
  error's text arrives over stdio and streamable-http alike, the bearer guard
  still answers 401 and 200, and a live smoke run before and after returned
  data in all 26 sections, each of them byte-identical.
- The descriptions of `get_history` and `get_financials` no longer repeat the
  allowed values their parameters already list. Every client pays for each
  tool description on every request, and these two said everything twice.
- For anyone calling the `client` module from Python rather than through
  MCP: the row cap is a keyword named `limit` in every function now. It used
  to be `max_rows` in eleven of them and `limit` in the rest, and
  `get_quotes` called its symbol cap `max_symbols`. The tools were always
  `limit` and are unchanged. `formatting.dataframe_to_records` accepts
  `None` and a `head=True` flag for frames ranked from the top, and the
  cache decorator takes an optional `worth_keeping` predicate.

### Fixed
- `--allowed-origins` on its own (or `YF_MCP_ALLOWED_ORIGINS`) locked every
  client out with HTTP 421. It switched the DNS-rebinding guard on with an
  empty `Host` allow-list, and the SDK matches every request's `Host` against
  that list, so nothing ever matched. The hosts are now derived from the
  origins, the same way the origins were already derived from
  `--allowed-hosts`.
- `get_financials` returned at most 60 line items and kept the last ones, so
  a longer statement lost its top without saying so. Apple's annual balance
  sheet has 69 rows, and Net Debt, Total Debt, Working Capital and Tangible
  Book Value were among the nine that went missing. Every line item is
  returned now, in the order Yahoo reports them.
- The in-memory ticker cache grew without bound. Every distinct symbol left a
  `yf.Ticker` behind, with whatever it had loaded, and nothing ever removed
  one. Over HTTP a caller decides how many symbols that is. Expired entries
  are now dropped on every insert and the cache holds at most 256, least
  recently used first out.
- A symbol shaped like an ISIN that Yahoo cannot resolve, say one with a wrong
  check digit, reached the model as a bare `Error executing tool`. yfinance
  resolves ISINs in the `Ticker` constructor and raises there, and the
  constructor was the one upstream call outside every `try`. It now answers
  as an unknown symbol, and a rate limit during the lookup as a rate limit.
  In `get_quotes` such a symbol used to fail the whole batch, and it is now
  listed under `not_found` like any other miss. The lookup no longer runs
  under the ticker cache's lock either, where one slow search held up every
  other tool call.
- A failing result cache failed the tool with it. Two processes sharing one
  cache directory can hold the database locked, and a damaged file raises on
  every read, and either error reached the model as `Error executing tool`.
  The cache now steps aside on its own errors: the data is fetched and
  returned as if caching were off, with a warning in the log.
- `get_news` offered up to 30 headlines and never delivered more than 10. It
  read yfinance's `.news`, which always asks for its default of ten, and
  Yahoo serves no more than ten per symbol anyway, whatever the request says.
  The count now goes upstream, and the ceiling is 10, the most that can ever
  arrive.
- `get_options` cut a wide chain to its 60 highest strikes. Chains come sorted
  by strike, and SPY carries some 300 per expiry, so the strikes around the
  current price, the ones most questions are about, were exactly the ones
  left out. The 60 per side are now centred where the contracts switch
  between in and out of the money, and a new `truncated` flag says when a
  chain was cut.
- `get_dividends` answered an unknown symbol with two empty lists, the same
  answer a real company that never paid a dividend gets, while every other
  tool says the symbol was not found. yfinance does tell the two apart, with
  `None` for an unknown symbol and an empty series for a real one, and the
  tool now does too.
- `get_shares` described its default as the full history. Without `start`,
  yfinance looks back 18 months and no further, so a question about share
  counts five years ago got a series that silently began 18 months back. The
  description now says so and tells the caller to pass `start` for anything
  older.
- `get_recommendations` carried a meaningless `index` of 0 to 3 on every row
  of the trend table, the frame's row counter. The rows are now keyed by
  `period` alone, which is what the counter stood next to. Option contracts
  from `get_options` carried the same counter and are now keyed by
  `contractSymbol`.
- With the result cache on, a `get_quotes` call in which every symbol missed
  was stored like any other answer, and repeating it within 30 seconds
  returned the same empty result without asking Yahoo again. The cache
  skipped empty results, but this one is a dict with a `count` of zero and
  never looked empty. Such an answer is no longer stored.
- The result cache swept expired entries at startup only, so a long-running
  HTTP server kept every answer nobody asked for again. Every hundredth write
  now sweeps as well.
- A port outside 1 to 65535, from `--port` or `YF_MCP_PORT`, got as far as
  uvicorn and ended in a traceback. It is a usage error now, with a message
  saying what the range is.

### Security
- Every action in the workflows is pinned to a full commit SHA, with the
  version in a comment, and both base images in the `Dockerfile` by digest
  next to their tag. A tag is a pointer its owner can move, and the publish
  workflow holds the credentials that push to PyPI and ghcr. Dependabot keeps
  SHAs and digests current, one pull request per release.
- The bearer guard checked HTTP requests and waved every other ASGI scope
  through unchecked. The SDK serves no WebSocket route today, so nothing was
  reachable that way, but the day one appears it would have been open. Only
  the lifespan scope passes now. A WebSocket handshake is closed with 1008
  before it is accepted, and any other scope type is not answered.

## [0.5.2] - 2026-09-14

### Changed
- Locked dependency updates: `mcp` and `mcp-types` 2.1.1 → 2.2.0, `lxml`
  6.1.2 → 6.1.3 and the linter `ruff` 0.16.5 → 0.16.7, plus the eleven
  transitive packages that had moved underneath them since the last refresh,
  among them `uvicorn` 0.52 → 0.53, `sse-starlette`, `anyio`, `curl-cffi`,
  `numpy` and `peewee`. Dependabot raises direct dependencies only, so the
  rest moves when someone asks. Only `uv.lock` moved, so the declared ranges
  in `pyproject.toml` are untouched and an installation from PyPI resolves
  the same way it did before. The container image builds against the
  lockfile and is therefore the one place the new versions actually land,
  which is what this release is for: the `:latest` image still carried the
  lockfile of 0.5.1.

  `lxml` 6.1.3 stops parsing external parameter entities when only internal
  ones were asked for, the XXE class of problem. It sits under the HTML table
  scraping in `yfinance`, so reaching it would take control of Yahoo's
  response, but an image without a known hardening is an image to rebuild.

  The `mcp` step is the one that needed a look, since the unit tests never
  travel through the SDK. The tool schemas are byte-identical across the two
  versions, and a tool error's text still reaches the caller, in-process and
  over streamable-http alike. One server default did change: an idle stateful
  streamable-http session now expires after 30 minutes, and a server holds at
  most 10 000 of them. A client that keeps the GET stream open, as the SDK's
  own does, never notices. Any other client gets a 404 after half an hour of
  silence and initialises again.

  The packages under `yfinance` got the treatment a `yfinance` bump gets: a
  live smoke run before and after, 26 sections with data both times, 24 of
  them byte-identical, and the two that differ are the market overviews,
  which carry live prices.

  The formatter is the part of a `ruff` bump that can change a repository
  without anyone asking for it, and `ruff format --check` reports every file
  unchanged on both steps.

## [0.5.1] - 2026-09-02

### Changed
- Refreshed the locked dependencies. Fourteen packages moved, all of them patch
  or minor: `mcp` and `mcp-types` 2.0.0 → 2.1.1, the linter `ruff`, and eleven
  transitive ones, among them `cryptography`, `pydantic`, `curl-cffi`,
  `protobuf`, `peewee` and `websockets`. The declared ranges in
  `pyproject.toml` are unchanged, so this reaches an installation from PyPI not
  at all and the container image by way of its locked build.

  `yfinance` stays where it is and gets its own change. The unit tests mock it
  completely, so they stay green through any shift in its behaviour and cannot
  say whether an upgrade broke something.

  The drift is what made the size of this refresh possible. Dependabot was
  watching the `pip` ecosystem, which does not read `uv.lock`, and every
  requirement in `pyproject.toml` is a `>=`, so there was never a constraint to
  raise either. The entry now names `uv`.
- **`yfinance` 1.6.0 → 1.7.0**, kept out of the refresh above and upgraded on
  its own. The unit tests mock yfinance completely, so they stay green through
  any change in its behaviour, field names or response shapes and say nothing
  about an upgrade at all. `tests/smoke.py` does, run against Yahoo once on
  either side of the bump: all 26 sections returned data both times and no
  field went missing. The two runs differ only where they must, in the market
  overviews, whose futures and European indices kept moving between them.

### Fixed
- **Tool error messages reach the model again.** `ToolError` derived from
  plain `Exception`, and since `mcp` 2.1.0 the SDK forwards the text only for
  errors deriving from its own `ToolError`. Everything else counts as
  unexpected: it is logged with a traceback and the caller is told
  `Error executing tool <name>` and nothing more.

  What went missing is the part that tells the model what to do next. The
  advice to look a symbol up with the `search` tool, the distinction between a
  wrong symbol and data that does not exist for that class of instrument at
  all, and the note that a rate limit simply needs a retry later. All of it was
  replaced by a bare statement that something failed, which leaves the model to
  guess.

  The mocked suite could not see it, because it stops at the client layer and
  never travels through the SDK. A test now makes that trip and asserts the
  text arrives.

## [0.5.0] - 2026-08-23

### Added
- **An optional bearer token for the HTTP transports.** Set
  `YF_MCP_BEARER_TOKEN` and every HTTP request must carry
  `Authorization: Bearer <token>`, or it gets HTTP 401 with
  `WWW-Authenticate: Bearer` and a body that reveals nothing about why. Until
  now anything that could route to the port could call every tool, and the only
  thing standing in front of it was the choice to bind to the loopback address.

  It stays **off by default**, because the ordinary case is a server on the
  machine that uses it, where a token guards against nothing. It is a single
  shared secret compared in constant time, not an OAuth flow — this server
  speaks for nobody and has no user to authorize. stdio ignores it and says so
  in the log: the client owns that process and nothing else can reach it.
  Serving HTTP without one now logs a warning naming the address anyone could
  reach.

  There is deliberately no command-line flag. An argument is visible in the
  process list to every other user on the machine and lands in shell history.

  A token does not make a port safe to publish. The data here is public and
  read-only, so the realistic damage is somebody spending your Yahoo rate
  limit. Beyond a trusted network, a reverse proxy that authenticates is still
  the answer.
- **`--version`.** The version was published in two places already, in the
  package metadata and in the MCP handshake, and neither is reachable from a
  shell: one needs an import, the other needs an open session. Anyone running
  the server from a container had no way to answer "which version is this?" at
  all. `benethos-yahoo-finance-mcp --version` now prints it, and
  `docker run --rm <image> --version` works the same way. The bug report
  template asks for exactly that, which is what brought the gap to light.
- A test keeps the README's tool list in step with the registry, in both
  directions. Adding a tool and forgetting its row leaves it working, tested and
  invisible to anyone reading the documentation, and a row left behind after a
  rename sends readers after something that does not exist.
- A test keeps the version examples in the documentation honest. The README
  install pin, the image tags in README and Compose file, and the placeholder in
  the bug report template must all name the current version, or the suite goes
  red. Three of them were missed during a release and caught only by sweeping
  the repository a second time.

## [0.4.1] - 2026-08-23

### Changed
- Refreshed the locked dependencies. Ten packages moved, all of them patch or
  minor and all of them transitive — `curl-cffi`, `httpx2`/`httpcore2`, `lxml`,
  `protobuf`, `idna`, `python-dotenv`, `pygments`, `ruff` and `uvicorn`. The
  declared ranges in `pyproject.toml` are unchanged, so this reaches an
  installation from PyPI not at all and the container image by way of its
  locked build. `mcp`, `yfinance` and `pandas` were already current.

### Added
- **The package now ships a PEP 561 `py.typed` marker.** Every module here is
  annotated and mypy runs as a CI gate, but none of that reached anyone who
  installed the package: a type checker treats an installed package without the
  marker as untyped and skips it entirely, however complete the annotations are.
  Checking a file that calls `client.get_quote(123)` against the installed
  wheel now reports `Argument 1 to "get_quote" has incompatible type "int"`
  where it previously reported only `module is installed, but missing library
  stubs or py.typed marker` and looked no further.

  Two separate guards, because a file that exists is not a file that ships. A
  test asserts the marker sits beside the code and is empty, and the release
  workflow opens the built wheel and refuses to upload one that does not contain
  it. Losing the marker breaks downstream type checking without failing a test,
  an import or the build, and a version once on PyPI cannot be replaced.

### Fixed
- **The licence links on the PyPI project page led nowhere.** The README is
  shipped verbatim as the package description, and PyPI renders that text
  without the repository around it, so the three relative `](LICENSE)` targets
  resolved to `pypi.org/project/benethos-yahoo-finance-mcp/LICENSE`. They now
  point at the file on GitHub. Anchor links are unaffected, PyPI rewrites those
  to `#user-content-…` and they work.

  A unit test now rejects any relative link target in the README, because this
  class of mistake cannot be repaired after the fact: PyPI re-renders the
  description only when a new distribution is uploaded.
- The container package page on GitHub said "No description provided". The
  description was never missing — `metadata-action` writes the OCI labels into
  the image configuration, and 0.4.0 carries all of them, but for a multi-arch
  image the package page reads the annotations on the **index**, the manifest
  list above the per-architecture manifests. Those were empty, because
  annotations default to the manifest level only. The release workflow now sets
  `DOCKER_METADATA_ANNOTATIONS_LEVELS: index,manifest` and passes the
  annotations to the build, so description, source, licence and version appear
  where GitHub looks for them. This takes effect with the next published
  release.
- The already-published 0.4.0 index was repaired in place with a one-shot
  `workflow_dispatch` job that rewrote it through `docker buildx imagetools
  create`. Nothing was rebuilt and no layer was re-uploaded — the
  per-architecture manifests kept their digests, the `created` label still reads
  `2026-08-16T20:56:00.877Z`, and only the index itself was written anew.

  **The `0.4.0`, `0.4` and `latest` tags therefore resolve to a new index
  digest**, `sha256:284e11e5…` instead of `sha256:8b184a89…`. Anyone who pinned
  the old digest has to repin. The description picked up on the way is the
  current repository description, which has grown since the release, so the
  image now advertises "read-only, stdio or HTTP".

  The job was removed again once it had run, since every release from here on
  annotates the index by itself.

## [0.4.0] - 2026-08-16

### Changed
- Migrated to the **mcp 2.x SDK**. `mcp.server.fastmcp.FastMCP` was removed
  upstream and replaced by `mcp.server.mcpserver.MCPServer`. The requirement is
  now `mcp>=2.0.0,<3`, so the temporary cap from 0.3.1 is gone.
- Transport options are no longer written into mutable global settings. Host,
  port, URL path and the DNS-rebinding guard are passed to `MCPServer.run()` as
  explicit arguments, and stdio is handed none of them at all. This removes the
  cause of the HTTP 421 bug fixed in 0.3.0 rather than compensating for it.
  Tools, options and output shapes are unchanged by the migration itself.
- **Docker Compose now publishes the port on `127.0.0.1` only.** The server has
  no authentication of its own and has no business on the LAN. It stays reachable
  from the host, including from Windows when Compose runs in WSL. To expose it,
  remove the prefix from the `ports:` entry and put a reverse proxy with
  authentication in front.
- **The tool descriptions are roughly a third smaller**, from about 23,200 to
  16,400 characters. That is what an MCP client places in the model's context on
  every single request, so it is paid continuously. Almost none of it came from
  rewording: a quarter of the payload was one paragraph repeated 17 times,
  warning that a ticker is not an ISIN, and that warning no longer applies.
- The compose volume is declared as `cache` rather than
  `benethos-yahoo-finance-mcp-cache`, since Compose prefixes it with the project
  name anyway. An existing volume is not carried over.

### Added
- Tool **`get_market`** — trading status and headline index summary for a
  market, taking one of eight fixed market keys (`US`, `GB`, `ASIA`, `EUROPE`,
  `RATES`, `COMMODITIES`, `CURRENCIES`, `CRYPTOCURRENCIES`) rather than a
  ticker. Answers whether a market is open and when it next opens or closes,
  plus price, previous close and change for the headline indices. Only `US`
  serves a trading status upstream, so `status` is `null` for the other keys
  while the index summary works for all of them.
- The container image is **published to the GitHub Container Registry** on every
  release, as `ghcr.io/benethos-hub/yahoo-finance-mcp`, built for `linux/amd64`
  and `linux/arm64`. Tags follow the release: `0.4.0`, `0.4` and `latest`. Until
  now the image existed only for whoever cloned the repository and built it
  themselves. Authentication uses the automatic `GITHUB_TOKEN`, so the project
  stores no registry credentials. The workflow can also be triggered by hand,
  which builds and pushes `edge` from `main` without touching PyPI.
- The server now reports a human-readable `title` ("Unofficial Yahoo Finance
  MCP Server") next to its programmatic `name`. The 1.x SDK defined the field
  but never passed it through, so clients had only the name to display.
- The server now reports its own package version in the handshake instead of an
  empty string.
- Two tests covering gaps found during the migration: the default URL path of
  each HTTP transport, and that stdio receives no transport security settings.
- Server-level `instructions`, sent once at handshake rather than per request.
  They collect what holds across the whole server: the symbol rules, that empty
  results are normal for the wrong instrument type, that rate limits are
  temporary, that **currencies are never converted**, and that most tools cap
  their results **silently** — only `get_history` and `get_quotes` report a
  `truncated` flag. Note that not every client surfaces this field.
- **Python 3.14** in the CI matrix and the package classifiers. Both had stopped
  at 3.13 while the documentation claimed the project was verified on 3.14.
- README badges for CI status, PyPI version, supported Python versions, test
  coverage and licence.
- A bug report issue form. Most reports this project can expect are not defects,
  so it asks up front to rule out rate limiting, fields that are empty by design
  for the instrument type, and symbols that are neither a ticker nor an ISIN.
- A `## Trademarks` section in the README. The disclaimer already named them,
  buried among five other bullet points.
- `compose.yaml` now states the build-or-pull choice instead of only supporting
  one of them. It still builds as shipped, and swapping two commented lines
  makes it pull the published image, at which point the file is all an operator
  needs. A single file was kept deliberately: there is one service and exactly
  one thing that differs between developing and operating, so a second file
  would duplicate ports, volumes and environment for the sake of two lines.
- A `docker run ghcr.io/...` example in the README. Pulling the published image
  is now the shortest path to a running server, so it leads the Docker section
  and building it yourself follows as the alternative.
- A `## Compatible clients` section in the README, grouped by transport rather
  than by product name. MCP is not tied to one application, and the question a
  reader actually has is which start command their client needs. Naming clients
  alone would also age badly, while the three transports do not.

### Fixed
- **The example prompts were rewritten.** Several asked for things the tools do
  not deliver as written — the 50/200-day moving averages, which `get_quote`
  returns ready-made, an average daily volume that no tool reports, and a
  drawdown "since inception" that the 250-row cap silently reduces to the last
  year at the default daily interval. They now ask questions that hold, and the
  two options and filings examples say `[US Ticker]`, since Yahoo carries
  neither outside the United States.
- The closing note claimed the server returns "only raw market data". It does
  not compute anything itself, but it passes Yahoo's derived figures straight
  through — moving averages, P/E, beta, dividend yield, yearly change. The note
  now says what it meant.
- **`get_company_info` answered with a different symbol than it was asked
  about.** `"symbol"` sat first in the curated field list, so the copy loop
  overwrote the echoed input with Yahoo's resolved ticker. Asking about
  `US0378331005` returned `AAPL` while every other tool echoed the ISIN, which
  made results from different tools impossible to line up. The input is echoed
  now, and the resolved ticker is reported as `resolved_symbol` when it differs
  — so an ISIN gains the information instead of losing it. A plain ticker
  resolves to itself and the extra field is omitted, which is why this was
  invisible unless you passed an ISIN.
- Semicolons are gone from everything a reader or the model sees — nine tool
  descriptions, three parameter descriptions, seven CLI help texts, four error
  messages, the README and the specification. A house style rule the text had
  drifted away from. What remains sits inside code blocks, where a semicolon is
  Python rather than prose.
- The `get_options` and `get_sec_filings` descriptions now name the restriction
  that makes their results empty, so a model knows before calling rather than
  only from the error. `get_sec_filings` had said "equity-only", which is true
  but misses the larger limit — a non-US equity is an equity and still has no
  filings.
- **`get_options` and `get_sec_filings` claimed that valid symbols do not
  exist.** Both raised the standard "No data found for symbol X, use the
  'search' tool to look it up" whenever a result was empty, but for these two
  an empty result is the normal case for everything outside the United States.
  Yahoo lists option chains for US instruments only, and only SEC registrants
  file with the SEC. Probed live: `SAP.DE`, `NESN.SW` and `7203.T` — SAP, Nestlé
  and Toyota — were all reported as not found by both tools. A model asking
  about options on Toyota was told its ticker was wrong and sent to look up a
  symbol that was already correct. The message now names the reason and states
  that an empty result does not show the symbol is wrong. Telling the two cases
  apart for certain would need a second upstream request per failure, which is
  not spent here — the message stays accurate either way, just not decisive.
- The README's install-from-source example invoked `yahoo-finance-mcp`, a console
  script that was removed in 0.3.0 when the package was renamed, so the command
  as printed could only fail. It now uses `benethos-yahoo-finance-mcp`, verified
  by running it.
- Three statements in the documentation were false and are corrected. **WKNs**
  were described as something `search` resolves — it resolves none of them, so
  the advice led into a guaranteed-empty call. **Plain ISINs** were declared
  invalid as symbols, while all 18 symbol-taking tools return correct data for
  one, because Yahoo resolves them server-side. This is new upstream behaviour,
  so the claim was accurate when written. The bug report form repeated the ISIN
  claim, asking reporters to rule out a call that works.
- The specification claimed all CI jobs install from `uv.lock`, which stopped
  being true when the `fresh-install` job was added, and that Dependabot keeps
  the Python dependencies current, which it cannot do while every requirement is
  an open `>=` range.

### Removed
- `TODO.md`. Untouched since June, referenced by nothing, and its "Future
  features" section duplicated SPECS §11 under a heading pointing at SPECS §11.
  The two had already drifted apart.

### Maintenance
- **The container base image moves from `python:3.12-slim` to
  `python:3.14-slim`**, and the pinned uv image from 0.11 to 0.12. The image had
  been two Python releases behind the version the project is developed and
  tested on. The three slim images are the same size to within a megabyte, so
  nothing is traded here. Verified by building it, importing the full stack
  (pandas 3.0.5, numpy 2.5.2, lxml, curl_cffi), registering all 22 tools and
  serving HTTP from the running container.
- The `docker` CI job now also builds for **linux/arm64**. The release workflow
  publishes both architectures while CI only ever built amd64, so an
  arm64-specific break would have surfaced during a release rather than in the
  pull request that caused it.
- **The runtime dependency is plain `mcp` instead of `mcp[cli]`.** The extra
  exists for the `mcp` command (`dev`, `run`, `install`) and drags typer, rich,
  pygments, markdown-it-py, mdurl, shellingham and python-dotenv along with it.
  None of them is imported anywhere in this package, which brings its own
  argparse entry point, so a clean install drops from 59 packages to 51 and the
  container image loses roughly 14 MB. `mcp[cli]` moved to the `dev` extra, so
  `mcp dev` and the MCP Inspector stay available while working on the project.
  Verified with a full stdio round trip — handshake, tool listing and a live
  `get_market` call — against a fresh install of the built wheel.
- Broadened the package keywords from five to ten, adding `mcp-server`,
  `model-context-protocol`, `financial-data`, `market-data` and `stock-market`.
  They now mirror the GitHub repository topics, minus `python`, which says
  nothing on a Python index. Four classifiers were added alongside them —
  `Environment :: Console`, `Financial :: Investment`, `Artificial Intelligence`
  and `Information Analysis` — because PyPI lets visitors filter by classifier
  but not by keyword.
- Refreshed the lockfile: 29 packages moved to current releases, among them
  ruff 0.16.3, mypy 2.3.1, pandas 3.0.5, numpy 2.5.2, starlette 1.6.0 and
  uvicorn 0.52.3.
- **yfinance 1.4.1 → 1.6.0**, upgraded separately because the unit tests mock it
  completely and cannot detect a behavioural change in it. Verified three ways:
  the API surface this project uses is byte-for-byte identical between the two
  versions, the upstream changelog for 1.5.1 through 1.6.0 contains only fixes
  with no removals or renames, and a live run of `tests/smoke.py` returned real
  data for all 21 tools before and after the bump.

## [0.3.1] - 2026-08-16

### Fixed
- A fresh installation of 0.3.0 failed on startup with `ModuleNotFoundError: No
  module named 'mcp.server.fastmcp'`. The dependency was declared as
  `mcp[cli]>=1.28.0` with no upper bound, so a new install resolved to mcp 2.0,
  which removed `mcp.server.fastmcp` entirely. The requirement is now
  `mcp[cli]>=1.28.0,<2`. Support for mcp 2.x needs a real migration to its
  `MCPServer` API and is tracked separately.

### Added
- A `fresh-install` CI job that installs the built wheel into a clean
  environment **without** the lockfile and starts it. Every other job installs
  from `uv.lock`, which pins mcp to a working version and therefore hid this
  break from the entire test suite.

## [0.3.0] - 2026-08-16

Version 0.2.3 was prepared but never published, so its entries are folded in
here.

### Changed
- **Breaking:** the import package is now `benethos_yahoo_finance_mcp` (was
  `yahoo_finance_mcp`). Update any client configuration that runs the module
  directly, for example `"args": ["-m", "benethos_yahoo_finance_mcp"]`.
- **Breaking:** the `yahoo-finance-mcp` console script was removed. The single
  entry point is now `benethos-yahoo-finance-mcp`, identical to the PyPI
  distribution name.
- The server identity reported to MCP clients is now
  `benethos-yahoo-finance-mcp` (was `yahoo-finance`).
- The Docker image, the compose project, service, container and volume names,
  and the default cache directory all carry the `benethos-` prefix now. An
  existing cache directory is not migrated, so the first run after upgrading
  starts with an empty cache.
- The README title, the specification title, and the package description now
  lead with "Unofficial", making the absence of any affiliation with Yahoo
  explicit at first glance.

### Fixed
- HTTP transports bound to a non-localhost host (e.g. `0.0.0.0` in Docker) no
  longer reject remote clients with **HTTP 421** ("Invalid Host header"). The
  DNS-rebinding guard was locked to `localhost` at import time and never
  recomputed for the actual bind host, so containers, gateways, and any remote
  caller were refused. It is now derived from the real bind host: localhost
  keeps its protective allow-list, an exposed bind accepts any `Host` by default.

### Added
- `--allowed-hosts` / `YF_MCP_ALLOWED_HOSTS` and `--allowed-origins` /
  `YF_MCP_ALLOWED_ORIGINS` to explicitly lock down the `Host`/`Origin`
  allow-list on an exposed HTTP bind.

## [0.2.2] - 2026-06-25

### Fixed
- `__version__` now resolves correctly. It looked up the old distribution name
  (`yahoo-finance-mcp`), so the published 0.2.1 package reported
  `0.0.0+unknown`. It now queries the actual distribution name
  (`benethos-yahoo-finance-mcp`).

## [0.2.1] - 2026-06-25

### Added
- Published to **PyPI** as `benethos-yahoo-finance-mcp` (the `yahoo-finance-mcp`
  name was already taken by an unrelated project). Install with
  `uvx benethos-yahoo-finance-mcp` — no `git` required.

### Changed
- README install instructions now lead with the PyPI install; the git-URL
  (from-source) method is documented as a fallback.

## [0.2.0] - 2026-06-25

### Added
- Tool `get_quotes` — compact current quotes for several symbols in one call,
  with a per-symbol `not_found` list instead of failing the whole request.
- Tools `get_earnings` (upcoming + historical earnings with EPS estimate/actual
  and surprise), `get_estimates` (forward analyst earnings/revenue/EPS/growth
  estimates), and `get_upgrades_downgrades` (analyst rating changes). All are
  equity-only and return empty for ETFs/funds/crypto.
- `lxml` dependency (required by yfinance to scrape the earnings calendar).
- Tools `get_holders` (insider/institutional ownership breakdown with top
  institutional and mutual-fund holders), `get_insider_activity` (insider
  transactions, a 6-month purchases/sales summary, and the current roster),
  `get_sec_filings` (recent SEC filings with EDGAR/exhibit links), and
  `get_calendar` (upcoming earnings and dividend / ex-dividend dates). All are
  equity-only and return empty for ETFs/funds/crypto.
- Tools `get_shares` (shares-outstanding history) and `get_fund_data` (fund/ETF
  profile: overview, asset-class and sector weightings, top holdings;
  fund/ETF-only).
- Module-level browsing tools `get_sector` and `get_industry`, which take a
  sector/industry key (e.g. `technology`, `semiconductors`) instead of a ticker
  and return the overview, top companies, and (for sectors) ETFs/funds and the
  constituent industries.

### Changed
- `get_financials` now accepts `freq="ttm"` (trailing twelve months) for the
  income and cash-flow statements.

## [0.1.1] - 2026-06-25

### Added
- `uv.lock` and a uv-based development workflow (`uv sync`, `uv run`) as the
  recommended setup; the `venv` + `pip` path remains documented as an
  alternative.

### Changed
- Docker image now installs dependencies reproducibly from `uv.lock` via uv
  (instead of `pip`); runtime behavior is unchanged.
- README reorganized: a uv + Claude Desktop quick start is now the primary
  install example, followed by the other install methods; the standalone-server
  section leads with Docker.
- CI now installs via uv against the lockfile (`astral-sh/setup-uv` +
  `uv sync --frozen`) instead of `pip`; the `lint`/`test` job names are
  unchanged.
- CI builds the Docker image and smoke-tests that the container serves the
  HTTP endpoint (`docker` job).

## [0.1.0] - 2026-06-24

First public release.

### Added
- MCP server exposing Yahoo Finance data via `yfinance`.
- Tools: `search`, `get_quote`, `get_history`, `get_company_info`,
  `get_financials`, `get_dividends`, `get_news`, `get_recommendations`,
  `get_options`.
- `search` resolves company names, tickers, and ISINs to Yahoo symbols.
- Selectable transport via CLI: `stdio` (default), `streamable-http`, `sse`,
  with `--host` / `--port` / `--path` / `--log-level` options.
- Environment-variable equivalents for every CLI option
  (`YF_MCP_TRANSPORT`/`HOST`/`PORT`/`PATH`/`LOG_LEVEL`), with CLI > env >
  default precedence.
- `python -m yahoo_finance_mcp` entry point (alias for the server).
- Dedicated rate-limit handling (`RateLimitError`) and compact, JSON-safe
  output with row caps.
- Optional persistent result cache (SQLite) with per-tool TTLs — **opt-in, off
  by default** (it mainly helps across restarts; yfinance already reuses
  identical requests within a process). Configurable via `--cache`/`--no-cache`,
  `--cache-dir`, `--cache-ttl <NAME>=<SECONDS>`, and the `YF_MCP_CACHE` /
  `YF_MCP_CACHE_DIR` / `YF_MCP_CACHE_TTL_<NAME>` env vars.
- Dockerfile and `compose.yaml` to host the server over the streamable-HTTP
  transport. The image is configured entirely via environment variables (no
  default command args) and persists its result cache to a `/cache` volume.
- README "Example prompts" section with sample natural-language queries
  grouped by tool.
- Tooling: ruff (lint + format), mypy type checking, and pytest coverage
  (~90%), wired into CI; Dependabot for pip and GitHub Actions updates.
- Unit test suite (yfinance mocked, offline) and GitHub Actions CI.

[Unreleased]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.17.4...HEAD
[0.17.4]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.17.3...v0.17.4
[0.17.3]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.17.2...v0.17.3
[0.17.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.17.1...v0.17.2
[0.17.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.17.0...v0.17.1
[0.17.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.14.5...v0.15.0
[0.14.5]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.14.4...v0.14.5
[0.14.4]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.14.3...v0.14.4
[0.14.3]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.14.2...v0.14.3
[0.14.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.14.1...v0.14.2
[0.14.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.14.0...v0.14.1
[0.14.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.12...v0.14.0
[0.13.12]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.11...v0.13.12
[0.13.11]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.10...v0.13.11
[0.13.10]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.9...v0.13.10
[0.13.9]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.8...v0.13.9
[0.13.8]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.7...v0.13.8
[0.13.7]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.6...v0.13.7
[0.13.6]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.5...v0.13.6
[0.13.5]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.4...v0.13.5
[0.13.4]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.3...v0.13.4
[0.13.3]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.2...v0.13.3
[0.13.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.12.3...v0.13.0
[0.12.3]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.12.2...v0.12.3
[0.12.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.10.2...v0.11.0
[0.10.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.8...v0.9.0
[0.8.8]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.7...v0.8.8
[0.8.7]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.6...v0.8.7
[0.8.6]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.5...v0.8.6
[0.8.5]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.4...v0.8.5
[0.8.4]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.3...v0.8.4
[0.8.3]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.2...v0.8.3
[0.8.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.7.2...v0.8.0
[0.7.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.6.1...v0.7.0
[0.6.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.5.2...v0.6.0
[0.5.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/benethos-hub/yahoo-finance-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/benethos-hub/yahoo-finance-mcp/releases/tag/v0.1.0
