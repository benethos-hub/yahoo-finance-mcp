# Concept: architecture

Part of the [concept](../CONCEPT.md): section 3.

## 3. Architecture

<picture>
  <source srcset="../../assets/architecture/architecture-dark.png" media="(prefers-color-scheme: dark)">
  <img src="../../assets/architecture/architecture.png" alt="How a question gets answered: you ask in plain language in a chat app such as Claude Desktop, whose model picks one of the 24 read-only tools of this server and calls it. An agent working on a schedule is an MCP client of its own and calls the server directly. The server is reached over stdio or HTTP, fetches from Yahoo Finance through yfinance and hands back compact JSON, from which the answer or a report is written. Seven prompts are recipes you pick. No Yahoo account and no API key are needed.">
</picture>

The same path in the code (the picture above is the page
`assets/architecture/architecture.html`, which `assets/render_icon.py`
renders light and dark):

```
MCP client (Claude)  --stdio / HTTP-->  transport/  -->  server.py (MCPServer)
                                                              |
                                                    tools/<subject>.py
                                                  (schemas + descriptions)
                                                              |
                                                    yahoo/<subject>.py  --> cache.py
                                              (yfinance calls, error mapping)
                                                              |
                                          yfinance --> query1/2.finance.yahoo.com
```

`cli.py` resolves the settings, sets up the log, builds the server and hands
it to a transport. `tools/` and `yahoo/` have the same eight modules, one per
subject (quotes, company, analysts, ownership, options, funds, browse,
screener), so `tools/options.py` exposes exactly what `yahoo/options.py`
fetches.
`tools/status.py` is the ninth and has no twin: `server_status` asks Yahoo
nothing and answers from the process itself.

| Module | Responsibility |
|--------|----------------|
| `cli.py` | Command-line parser and `main()`: resolve settings, configure the log and the cache, create yfinance's cache folder for its owner only, build the server, hand it to `run_stdio` or `run_http`, which write the start lines. |
| `__main__.py` | Enables `python -m benethos_yahoo_finance_mcp` (delegates to `cli.main`). |
| `settings.py` | Every `YF_MCP_*` variable and flag, resolved once into a `Settings` dataclass (flag > env > default), plus the default cache TTLs and `hosts_from_origins`, the one rule for which `Host` follows from which origins, read by the start check and by the transport. The only module that reads the environment, apart from `NO_COLOR`, a terminal convention `logbook/formats.colours_wanted` reads for itself. |
| `server.py` | The server's identity and instructions, `build_server()`, and two overrides: `call_tool` refuses an argument the tool does not have and logs refused arguments, and `get_prompt` refuses a bad request with a fixed error that carries none of its input. In the initialize handshake the server names itself `benethos-yahoo-finance-mcp`, the name of its PyPI distribution, with the title "Unofficial Yahoo Finance MCP Server" for a person, the package version and the repository as its website, and `server_status` reports the same name and version. `server.mcp` builds a server on first use, for the one-liners that list what a client sees. Serving goes through `build_server`. |
| `prompts/` | The prompts a client offers a person, recipes in plain text that chain the tools (see §7a). `_base.py` holds the abstract `Prompt`, the `Symbol` argument and the shared `RESOLVE` and `RULES` texts, and each prompt is a subclass in the module of its name: `asset_analysis.py`, `compare.py`, `earnings_preview.py`, `event_calendar.py`, `etf_profile.py`, `dividend_calendar.py`, `find_symbol.py`. They ask Yahoo nothing and import nothing of the package. |
| `tools/` | The tools a client sees, thin: parameters, descriptions, and a call to the yahoo function of the same name. `_base.py` holds the `Symbol` parameter, the shared annotations and `register_tool`, which wraps every tool with its log line. `status.py` holds `server_status`, the one tool with no yahoo twin and no log line. |
| `yahoo/` | All yfinance usage, one module per subject. `tickers.py` builds the `Ticker` and holds the error mapping every subject shares. The only package that imports yfinance. |
| `cache.py` | Opt-in persistent result cache (SQLite) with per-tool TTLs. Off until `configure(settings)` enables it. |
| `formatting.py` | Convert pandas/yfinance output to compact, JSON-safe values. |
| `logbook/` | Every log line, as a function, and the one stderr handler. The only package that imports `logging` (see §4). |
| `transport/` | `stdio.py`, and `http.py`: each says what it starts, before it serves. `stdio.py` ends the process on Ctrl+C itself. `http.py` builds the HTTP app with the DNS-rebinding policy and the optional bearer guard in front, the SSE app wrapped so each request is answered once, served by uvicorn. stdio runs none of the HTTP half, though `http.py` is imported either way. `serve`, which `run_http` calls, imports uvicorn where it uses it, which saves stdio nothing, since the SDK's `sse_starlette` has loaded uvicorn already. |
| `errors.py` | `ToolError`, `SymbolNotFoundError`, `RateLimitError`. |
| `py.typed` | PEP 561 marker. Without it a type checker skips the installed package and every annotation in it goes unused. |

### Layers

Each top-level module or package imports exactly what its row names.
`tests/test_layers.py` reads every import from the source and checks it
against this table, both ways, and it checks that this table and its own
copy agree, so a new module needs a row in both and a new or dropped import
changes its row. The rows run from the bottom up: a unit imports only units
listed above it, so an import cycle cannot stand in the table even when
both copies carry it.

<!-- layers:start -->
| Unit | May import |
|------|------------|
| `__init__.py` | — |
| `errors` | — |
| `settings` | — |
| `logbook` | — |
| `formatting` | — |
| `cache` | `__init__.py`, `settings`, `logbook` |
| `yahoo` | `errors`, `logbook`, `cache`, `formatting` |
| `tools` | `errors`, `logbook`, `yahoo` |
| `prompts` | — |
| `server` | `__init__.py`, `errors`, `tools`, `prompts`, `logbook` |
| `transport` | `__init__.py`, `settings`, `logbook` |
| `cli` | `__init__.py`, `settings`, `logbook`, `cache`, `yahoo`, `server`, `transport` |
| `__main__` | `cli` |
<!-- layers:end -->

`tools` never imports `formatting`: a tool returns what yahoo built. Only
`__main__` imports `cli`, and only `yahoo` imports yfinance. Packages are
entered only through their `__init__.py`: a name taken from another package
must be in its `__all__`, and no import reaches into another package's
submodules. No module imports the package as a whole or loads a module by
its name through `importlib` or `__import__`, since the import reader would
not see such an edge. An attribute chain such as `logbook.calls` reaches only a submodule
the package exports. Inside a package a module imports only the package's shared
modules, `_base` in `tools/` and `prompts/`, `tickers` in `yahoo/`,
`_describe`, `access` and `formats` in `logbook/` and none in `transport/`,
and a shared module only those named before it, so one subject never
imports another. Every subject of `tools/` has its twin in `yahoo/`, and
each tool hands on to the function of its name in the module of its name.
Each library has its homes in the same way: pandas only in `formatting`, so
`yahoo` handles frames without importing it, SQLite only in `cache`,
uvicorn, starlette and `socket` only in `transport`, pydantic in `server`,
`tools` and `prompts`, and the SDK in `errors`, `server`, `tools`,
`prompts`, `transport` and `cli`, nowhere in `yahoo`. A library imported
anywhere without such a line fails the test. A library a unit names for the
type checker only, the SDK in `cli` and `prompts` and starlette in `transport`,
stands under `if TYPE_CHECKING:` there. `tests/test_layers.py` holds each of these rules.
