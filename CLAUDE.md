# Working guidelines for Claude

How to work in this repository. Read this before making changes. See
[docs/CONCEPT.md](docs/CONCEPT.md) for what the project is and does, and
[docs/concept/](docs/concept/) for each topic.

## Golden rules

1. **Virtual environment only.** Never use the global Python/pip. Work inside a
   virtual environment — a `uv`-created `.venv` counts as one, so `uv run ...`
   satisfies this rule. Without uv, invoke the project venv interpreter:
   - `.\.venv\Scripts\python.exe ...` (PowerShell)
   - `.venv/Scripts/python.exe ...` (Bash on Windows)
   Install deps into the venv (`uv sync --extra dev`, or `-e .` / `-e ".[dev]"`).
2. **English in the repo.** All code, comments, docstrings, and docs are in
   English. (Conversation with the user may be in German.)
3. **stdio is sacred.** stdout carries the MCP JSON-RPC stream. Never `print()`
   to stdout from server/library code. Log to **stderr** only.
4. **Read-only domain.** This server only reads market data. Do not add write
   or trade operations, and do not authenticate to Yahoo or any paid feed (see
   non-goals in docs/CONCEPT.md). Guarding this server's own HTTP port is a different
   thing and is allowed — see `transport/http.py`.

## Environment

- Windows, PowerShell or Bash. Python 3.11-3.15 (3.11.5 at least, developed
  on 3.15).
- Set up (recommended): `uv sync --extra dev` (creates `.venv`, installs the
  versions pinned in `uv.lock`). Without uv: `py -m venv .venv` then
  `.\.venv\Scripts\python.exe -m pip install -e ".[dev]"`.
- Run the server (stdio): `uv run benethos-yahoo-finance-mcp`, or
  `.\.venv\Scripts\python.exe -m benethos_yahoo_finance_mcp`. For HTTP
  transports and Docker/Compose hosting, see the README (`--transport`) and
  `containers/README.md`.

## Project layout

```
src/benethos_yahoo_finance_mcp/
  cli.py          # parser + main(): settings, log, cache, yfinance's folder, build, hand to transport
  __main__.py     # enables `python -m benethos_yahoo_finance_mcp`
  settings.py     # every YF_MCP_* variable and flag, resolved once, TTL defaults
  server.py       # instructions + build_server(), unknown tool arguments refused and logged, prompt errors without input
  prompts/        # the prompts a client offers, recipes in plain text that chain the tools
    _base.py      #   Prompt (the abstract base), Symbol, RESOLVE, RULES
                  #   one module per prompt, named like it, dividend_calendar.py the one
                  #   taking share counts, which reach no tool and no log line
  tools/          # the tools a client sees, one module per subject, thin
    _base.py      #   Symbol, READ_ONLY, register_tool (adds the log line, packs the result as compact text)
    status.py     #   server_status: plain text, no log line, asks Yahoo nothing
  yahoo/          # all yfinance access, the eight subjects of tools/, status has no twin
    tickers.py    #   get_ticker, upstream(), searched(), reachable(), normalize(), last_answer(), private_cache_folder()
  cache.py        # opt-in persistent result cache (SQLite) with per-tool TTLs
  formatting.py   # pandas/yfinance -> compact JSON-safe values
  logbook/        # every log line as a function, the one stderr handler
    _describe.py  #   what a line may carry: printable(), subject(), size()
    output.py     #   the one stderr handler, other libraries' lines made printable, their tracebacks without text
    formats.py    #   how a line looks, plain or in colour
    access.py     #   uvicorn's request log, without the query string
    lifecycle.py  #   the lines: starting, the guard, settings ignored
    calls.py      #   the lines: one per tool call, arguments refused
    cache.py      #   the lines: the result cache's state and failures
    upstream.py   #   the lines: rate limits, an unexpected error, a missing constant
  transport/      # stdio.py (Ctrl+C), http.py (start lines, Host allow-list + optional bearer guard, one answer per SSE request)
  errors.py       # ToolError / SymbolNotFoundError / RateLimitError
  py.typed        # PEP 561 marker, without it the annotations reach nobody
tests/            # mocked, offline unit tests (+ live smoke.py, not collected), FakeTicker and FakeSearch in fakes.py,
                  #   workflow, script, tracked-file and Markdown link readers in repo_helpers.py,
                  #   credential patterns in content_helpers.py, shared fixtures in conftest.py
                  #   (patch_ticker, yahoo_answers, which answers yfinance's own requests, call_tool)
  yahoo/          #   one test file per yahoo module, test_tickers.py included,
                  #   plus the cross-module test_empty_answers.py and test_outage.py
docs/
  CONCEPT.md      # what the server is for and its scope, and where each section is
  concept/        #   one file per topic, the sections under their numbers
  RELEASING.md    # the steps of a release, in order
  TOOL-SIZES.md   # what each tool's definition and answer cost, the definition table written by
                  #   scripts/sync_tool_sizes.py, the answer table measured by tests/smoke.py
scripts/
  sync_tool_sizes.py  # writes the size of each tool definition into docs/TOOL-SIZES.md, their total into README
containers/
  README.md       # hosting with Docker and Compose
  images/yahoo-finance-mcp/Dockerfile   # build context: the repository root
  production/     # compose.yaml + Caddyfile + .env.example, the published image
  development/    # compose.yaml, built from the checkout, port 8001
  check_compose.py  # the docker job of CI: both Compose files loopback only, every capability dropped, and what their folder says
  smoke_stdio.py    # the docker job of CI: the image lists its tools over stdio
.github/workflows/
  ci.yml          # brand, lint, test, lowest-versions, audit, coverage-badge, codeql, dockerfile-lint (the organisation's workflows), fresh-install, docker (HTTP and stdio smoke tests)
  publish.yml     # PyPI, ghcr, the two .mcpb bundles, MCP Registry on a published release, through the organisation's actions, a manual run on main the trial
  freshness.yml   # daily and after each Publish run: the organisation's freshness report with its newest and index jobs, do the newest versions allowed still work, two issues
  codeql.yml      # weekly: the organisation's CodeQL analysis, the security and the quality queries on code nobody changed, findings under Security
.github/dependabot.yml   # weekly proposals for uv, the actions, the Dockerfile and the production compose file
.github/ISSUE_TEMPLATE/  # the bug report form, its version example read by test_packaging.py
.github/publish/   # one folder per place a release is listed, read by publish.yml
  mcp-registry/   # server.json (the entry, its bundle hash filled in at release)
  mcpb/            # Claude Desktop bundles: manifest.json, server.py, build.py (pinned, and --auto-update from it),
                   #   sync_manifest.py (writes the manifest's tools and prompts from the server)
assets/           # render_icon.py, old copies of the icon
  brand/          # icon.svg, and icon.png (512x512) and social-preview.png (1280x640) exported from it
  architecture/   # architecture.html, and architecture.png and architecture-dark.png rendered from it
SECURITY.md       # how to report a vulnerability, and what the server guards
glama.json        # names the maintainers who may claim the Glama listing
.githooks/        # pre-commit: refuses staged tokens, keys and local state files
```

The brand folder follows the rules of the benethos-hub organisation, kept in
its `.github` repository. `assets/render_icon.py` writes both PNGs there, and
the `brand` job in CI fails when one is missing, has the wrong size or is older
than the SVG. The icon files directly in `assets/` are the copies from before
the brand folder. The MCP Registry entries up to 0.8.5 point at them on main,
so they stay until those entries no longer matter.

The architecture diagram of the README and of CONCEPT §3 is the page
`assets/architecture/architecture.html`. Edit it, look at it in a browser
(`#dark` in the address for the dark colours), and run
`uv run assets/render_icon.py --diagram`, which needs Chrome, Edge or
Chromium and writes both PNGs beside it. Each PNG names the hash of the page
and of the icon it was rendered from, and `tests/test_assets.py` fails when
one was not rendered again after a change, or when the page states another
number of tools or prompts than the server has.

Keep the layers separate: **tools stay thin** and hand their arguments to the
yahoo function of the same name. Put any new yfinance call in `yahoo/`, never
in a tool. `tests/test_layers.py` holds the import table (which unit imports
which, checked in both directions, bottom to top), so a new top-level
module or package needs a line there and a new or dropped import changes its
row, in that table and in the copy CONCEPT §3 shows a reader, which a test
holds to it. The same
file names, for every library, the units that may import it
(`LIBRARY_HOMES`) and which of them import it for the type checker only
(`TYPING_ONLY`), and keeps the environment out of every module but
`settings.py`, `NO_COLOR` in `logbook/formats.py` excepted. Packages are entered only through their `__init__.py`, so a
new public name goes into its `__all__`. Inside a package a module imports only
the package's shared modules, `_base` in `tools/` and `prompts/`, `tickers` in
`yahoo/`, `_describe`, `access` and `formats` in `logbook/`, none in
`transport/`, and the table `SHARED` in `tests/test_layers.py` names them.

**Logging goes through `logbook/`.** No other module imports `logging`. A new
line is a function in `logbook/lifecycle.py`, `calls.py`, `cache.py` or
`upstream.py`, taking parameters from the vocabulary in
`tests/test_logbook_catalog.py`, and it never carries a search query, the
token, a URL's query string, Yahoo's data, a prompt's argument or the text
of an error this server raised (see CONCEPT §4). A failure of this machine,
a locked cache file say, is written with its message through
`_describe.fault`, and an unexpected exception while asking Yahoo with its
traceback.
A tool writes no line of its own, `register_tool` writes one per call.
`server_status` is registered past it and writes none, see CONCEPT §4.
`logbook/formats.py` reads `NO_COLOR` from the environment itself, the one
exception to `settings.py` being the only module that does.

## How to add or change a tool

1. Add the data-fetching logic to the matching module in `yahoo/`. Put every
   yfinance call inside
   `with tickers.upstream("Failed to load ... for {symbol!r}"):`, which routes
   failures through `wrap_upstream` so rate limits map to `RateLimitError`
   and other errors keep context. An exception that means "no such data for
   this symbol" goes in its `not_found=`, with the symbol as `symbol=`, and
   becomes a `SymbolNotFoundError`, whose reason, such as
   `tickers.EQUITY_ONLY_REASON`, goes in `not_found_reason=`. A route that
   answers an unknown symbol with one HTTP status names it in
   `not_found_status=`.
   A call to Yahoo's search goes through
   `tickers.searched(query, message, **kwargs)`, never `yf.Search` directly,
   so an error answer is an error and not an empty result.
   Get the ticker with `tickers.get_ticker`,
   called through the module so the tests' one patch reaches it. On an
   empty result call `tickers.reachable(ticker, message)` first, which
   raises when Yahoo is down or answered with an HTTP error status, and only
   then raise `SymbolNotFoundError(symbol)`, with a `reason=` such as
   `tickers.EQUITY_ONLY_REASON` where the symbol is right but carries no
   such data. Echo the symbol as
   `tickers.normalize(symbol)`. Decorate the function with
   `@cache.cached("<category>")` and add that category with a TTL to
   `settings.DEFAULT_TTLS` (the cache is opt-in, and the decorator is a no-op
   until enabled). If "nothing found" is a non-empty value, pass
   `worth_keeping=` so it is not cached. Export it from `yahoo/__init__.py`.
2. Convert pandas output with `formatting.dataframe_to_records` / `to_jsonable`.
   It takes `None`, caps at `max_rows` and keeps the tail. Pass `head=True` for
   a frame ranked from the top. Cap silently only where the tail or head is
   obviously what a caller wants, and otherwise report `truncated`.
3. Expose it in the `tools/` module of the same name and add it to that
   module's `register()` with a short title, which a client shows a person in
   place of the name (a test wants one per tool, no two alike). The bundle
   manifest in `.github/publish/mcpb/` lists every tool with the first
   sentence of its docstring. `uv run python
   .github/publish/mcpb/sync_manifest.py` writes that list from the server,
   and `tests/test_mcpb.py` fails until it has run. A changed docstring
   also changes the size of the tool's definition, which
   `uv run python scripts/sync_tool_sizes.py` writes into
   `docs/TOOL-SIZES.md`, with the total in the README, and `tests/test_tool_sizes.py`
   fails until it has run.
   `register_tool` gives it the shared
   `readOnlyHint`/`openWorldHint` pair every tool carries (a test asserts it
   for all of them, `server_status` excepted) and its log line. The
   **docstring becomes the tool description** Claude sees — write it for an
   LLM caller, and leave allowed values to the parameter descriptions rather
   than repeating them. Say when to use the tool and name the sibling to
   take instead (`get_quotes` for several symbols, `get_fund_data` for an
   ETF). Glama's tool definition score weighs exactly this, and it was what
   the three weakest descriptions lacked.
   Give every parameter an `Annotated[type, Field(description=...)]` (reuse
   the `Symbol` alias for ticker arguments, and `Methodology` in
   `tools/analysts.py` for the EPS basis), and add `ge`/`le` bounds for numeric
   limits. A row cap is called `limit`, in the tool and in the yahoo function.
   Its ceiling is a `*_MAX` constant in the yahoo module, exported from
   `yahoo/__init__.py` and used as the schema's `le`, and
   `tests/test_server.py` holds every number a description names to its
   constant.
4. Add unit tests in `tests/yahoo/test_<module>.py` using the `FakeTicker`
   pattern (the `patch_ticker` fixture of `tests/conftest.py` patches
   `tickers.get_ticker`, and `yahoo_answers` serves yfinance's own requests
   where its handling of an answer is what the test is about).
   `tests/yahoo/conftest.py` puts an empty `FakeSearch` in place of
   `tickers.yf.Search` for every test there, and a test that needs results
   patches in its own `FakeSearch(news=..., quotes=...)`. Do not hit the
   network in tests. Add a call to
   `SIZE_CALLS` in `tests/smoke.py` and a measured row to the answer table
   in `docs/TOOL-SIZES.md`, its number from the last section of
   `uv run python tests/smoke.py`.
5. A new tool also needs its name in `EXPECTED_TOOLS` of
   `tests/test_server.py` and its arguments in `TOOL_ARGS` of
   `tests/test_tools_integration.py`, a row in the README's tool table, a
   row in the tool table of CONCEPT §7 with each bounded parameter written
   as `` `limit` 1-25 (=8) ``, and the row of its cache category in the TTL
   tables of the README and CONCEPT §8a. The count of tools stands in the
   README, in `docs/concept/architecture.md` and `tool-coverage.md` and on
   the architecture page, whose PNGs are then rendered again.
   `tests/test_docs.py`, `tests/test_cache.py` and `tests/test_assets.py`
   name each place that is behind.

## How to add or change a prompt

1. Add a module to `prompts/` named like the prompt, with one subclass of
   `Prompt` from `_base.py`. Set `name` (the module's name) and `title`, and
   write `render`: its parameters become the arguments, each with an
   `Annotated[str, Field(description=...)]` (reuse `Symbol`), its docstring
   the one-line description. Every argument is a string, a later one may
   be optional. **`render` is a plain template:** an optional argument
   defaults to `""`, goes into the text as it came, and the text says in
   words what an empty one means. No `or` default and no `if` that picks
   another sentence, so the manifest's text with the arguments put in is
   exactly what a client gets. `tests/test_prompts.py` checks it for every
   prompt. Both bundles set `prompts_generated` and `tools_generated`,
   since Claude Desktop's own check keeps the placeholder of an empty
   argument and refuses every such prompt (CONCEPT §7a). Do not take the
   flags out of the pinned manifest.
2. Write the text for the model. Name tools and the fields they return in
   backticks, start with `RESOLVE` where an argument may be a company name,
   and end a data recipe with `RULES`. `tests/test_prompts.py` fails on a
   backticked name that is neither a tool nor listed there as a field.
3. Add an instance to `_PROMPTS` in `prompts/__init__.py`, whose order is the
   order a client lists them in. After adding or changing a prompt, run
   `uv run python .github/publish/mcpb/sync_manifest.py`, which writes the
   manifest's `prompts` from the server, `tests/test_mcpb.py` fails until
   it has. A new prompt, or a changed title, description (the docstring of
   `render`) or argument, also changes the prompts' total in
   `docs/TOOL-SIZES.md`: run `uv run python scripts/sync_tool_sizes.py`,
   `tests/test_tool_sizes.py` fails until it has. A changed recipe text does
   not, `prompts/list` carries no text. A new prompt also goes into the list
   of `test_the_client_lists_seven_prompts_in_this_order` in
   `tests/test_prompts.py`, a data recipe into the list of
   `test_every_data_recipe_ends_with_the_rules`, and the count of prompts
   stands in the README, `docs/CONCEPT.md`, `docs/concept/architecture.md`,
   `prompts.md` and on the architecture page, whose PNGs are then rendered
   again.
4. A prompt asks Yahoo nothing and writes no log line. One that takes
   personal data says so in README, CONCEPT §7a and SECURITY.md and keeps it
   out of every tool call, as `dividend_calendar.py` does with share counts.
   Examples and tests use invented values, never a real portfolio.

## Verifying

Commands use uv (recommended). The venv interpreter forms
(`.venv/Scripts/python.exe -m ...`) work too.

- Tests: `uv run pytest -q` (must stay green, offline).
- Lint + format: `uv run ruff check .` and `uv run ruff format .`
  (CI checks `ruff format --check`).
- Types: `uv run mypy`.
- Coverage (CI floor 80%, measured in `test / Python 3.15` only, the other
  versions run without it):
  `uv run pytest --cov=benethos_yahoo_finance_mcp --cov-fail-under=80`.
- Inspect what the client sends to Claude (no Desktop restart needed):
  ```
  uv run python -c "import asyncio,json;from benethos_yahoo_finance_mcp.server import mcp;print(json.dumps([t.model_dump() for t in asyncio.run(mcp.list_tools())],indent=2,default=str))"
  ```
- Live check against Yahoo: `uv run python tests/smoke.py`.
- When Claude Desktop runs the server from this checkout, `uv sync` on
  Windows cannot replace the server's `.exe` in `.venv` (os error 32). Run
  the checks in a second environment instead, with
  `UV_PROJECT_ENVIRONMENT` pointing at a folder outside the repository.
- After changing tool signatures/docstrings, **fully restart Claude Desktop**
  (quit from the tray, not just close the window) to reload the tools.

**The gates above do not cover a `yfinance` upgrade.** The unit tests mock
yfinance completely and stay green through any change in its behaviour, field
names or response shapes, and the `fresh-install` CI job only catches errors
at import, registration and start. Bump it on its own, run `tests/smoke.py` **before** the bump as a
baseline and again afterwards, and compare the sections. It exits with 1 when a
section or one of its lists comes back empty, `announced` of `get_calendar`
excepted, but a wrong value still passes, and with 3 when Yahoo rate-limits the run, does not answer in time or serves its
outage page.
Without the baseline a green run afterwards cannot be told apart from Yahoo
simply having a good day.

**They do not cover an `mcp` upgrade either.** Most of the suite stops at the
yahoo package and never travels through the SDK, so a change in the layer between the tools
and the client passes every gate. Version 2.1.0 did exactly that: it began
forwarding a tool's error text only for exceptions deriving from the SDK's own
`ToolError`, and the messages here reached the model as
`Error executing tool <name>` and nothing else, with 246 tests green. On any
`mcp` bump, read the release notes for behaviour changes around tool results,
errors and schemas, and exercise a tool through `mcp.call_tool` rather than
trusting the suite. `tests/test_tools_integration.py` is where that happens,
and it now asserts the message text as well.
`tests/test_protocol_revisions.py` does the same over HTTP, with the SDK's
own client on each protocol revision it speaks, behind the bearer guard.
A `MCPDeprecationWarning` fails the suite (`filterwarnings` in
`pyproject.toml`), so an SDK that announces it will drop something the
registration of the tools and prompts uses turns the bump red, not the
major that removes it.
`tests/test_tool_sizes.py` turns red when a new `mcp` or `pydantic` writes
a tool's definition differently, since the table it holds counts the
definitions as the server sends them. A red run there after a bump is the
schema diff to read, not a number to rewrite unseen.

## Conventions

- Type hints everywhere, `from __future__ import annotations` at the top,
  which ruff's I002 asks of every file with code in it.
- Surface expected failures as `ToolError` subclasses with concise messages —
  never leak a raw traceback to the client. `errors.ToolError` derives from the
  SDK's own `ToolError`, and that is what carries the message: anything else
  raised from a tool is reported to the client as `Error executing tool <name>`
  with the text dropped.
- Default tool output is compact JSON. Keep responses small (row caps) to
  respect the client's token budget.
- ruff's `BLE` rule is on: a bare `except Exception` carries
  `# noqa: BLE001` with its reason in the comment, and there are nine such
  places, each a deliberate fallback.
- **The concept moves with the code.** `docs/CONCEPT.md` is the overview,
  and `docs/concept/` holds one file per topic. A change that departs from
  them changes them in the same commit. The sections keep their numbers:
  "CONCEPT §4" in the code or in a document names section 4, and the
  overview's table leads to it.
- **A document is named for its subject.** One that stands directly in
  `docs/` is written in capitals: `CONCEPT.md`, `RELEASING.md`,
  `TOOL-SIZES.md`. One that
  grows too long becomes an overview, and its parts go into a folder of the
  same name in lowercase beside it: `CONCEPT.md` and `concept/`. A part is
  named in lowercase with hyphens. It starts with the name of its document,
  as in `# Concept: tools`, and a line that leads back to the overview. The
  overview lists every part in a table. `README.md`, `CHANGELOG.md`,
  `SECURITY.md` and `CLAUDE.md` stay where GitHub and the tools look for
  them. `tests/test_docs.py` checks the links and the parts.

## Git / commits

- Commit only when the user asks. Use clear, descriptive messages.
- Every CI job must pass before a merge, and the branch protection of main
  requires each of them. A new job is added to the required checks once it
  has run. `brand`, `lint`, `test`, `lowest-versions` and `audit` call the
  reusable workflows of benethos-hub/.github at main, so their checks are
  named `<job> / <name>`, for example `test / Python 3.15`. Renaming such a
  job renames its checks, and the required ones have to follow.
  `coverage-badge`, `codeql` and `dockerfile-lint` are the exceptions.
  `coverage-badge` runs on a push to main only, to publish the coverage
  badge on the `badges` branch. `codeql` and `dockerfile-lint` file what
  they find under Security, Code scanning, where it is read and fixed or
  dismissed with a reason, so a required check would add nothing. None of
  the three is one.
- `lowest-versions` installs the oldest versions `pyproject.toml` allows,
  runs the tests and audits those versions. When it goes red, raise the lower
  bound it names in the same pull request. `audit` checks every version in
  `uv.lock` against PyPI and OSV. A vulnerability without a fix yet is waived
  by its ID with `ignore-vulns`, in both jobs alike.
- Do not commit `.venv/`, `__pycache__/`, or `*.egg-info/` (already gitignored).
- The pre-commit hook in `.githooks/` refuses staged files that hold a
  token, a key or local state (an `.env`, a folder `secrets/`, the result
  cache) and staged lines that look like a credential, showing only the
  start of each. It is enabled once per clone with
  `git config core.hooksPath .githooks`. CI does not run it, so
  `tests/test_repo_content.py` holds every tracked file to the same
  patterns, and besides to no e-mail address on a domain not reserved for
  examples and no path of a machine or a user. The patterns stand in
  `tests/content_helpers.py` and in the hook, a change to one changes the
  other. `tests/test_pre_commit.py` runs the hook on the same lines. A
  line that must show such a form, such as an invented token in a test,
  ends with `pragma: allowlist secret`.

## Releasing

A release is its own `release/X.Y.Z` branch and PR. The steps in order, from
the refresh of every pin to what is checked after the publish:
[docs/RELEASING.md](docs/RELEASING.md).
