# Tool sizes

What the tools cost a client: the size of each definition, which a client
loads in every session, and the size of each answer, which it pays only
when it calls the tool. What the tools do stands in
[CONCEPT §7](concept/tools.md).

## What a tool costs

Every client loads the definition of every tool in every session, whether
the model calls the tool or not, so a longer description costs something in
each conversation. The table counts each entry of `tools/list` as the
server sends it, in characters of compact JSON: the name, the title, the
description, the input and output schema and the hints. That is the number
`scripts/sync_tool_sizes.py` writes and `tests/test_tool_sizes.py` holds, so a
changed docstring, parameter or title needs the script run again, and so
does a prompt with a new name, title, description or argument, for the
prompts' total below the table.

The tokens are an estimate, the characters divided by four, a rule of thumb
for English text. They are no count by a model's tokenizer. A model counts
in its own tokens, and the client decides how much of a definition reaches
it, so the estimate gives the order of size and not the bill.

<!-- tool-sizes: written by scripts/sync_tool_sizes.py -->

| Tool | Description | Definition | Tokens, estimated |
|------|------------:|-----------:|------------------:|
| `search` | 287 | 882 | 220 |
| `get_quote` | 727 | 1,144 | 286 |
| `get_quotes` | 558 | 1,019 | 255 |
| `get_history` | 658 | 1,814 | 454 |
| `get_company_info` | 591 | 1,023 | 256 |
| `get_financials` | 546 | 1,310 | 328 |
| `get_dividends` | 524 | 957 | 239 |
| `get_news` | 403 | 933 | 233 |
| `get_calendar` | 827 | 1,263 | 316 |
| `get_shares` | 395 | 1,274 | 318 |
| `get_recommendations` | 500 | 942 | 236 |
| `get_earnings` | 612 | 1,610 | 402 |
| `get_estimates` | 445 | 1,327 | 332 |
| `get_upgrades_downgrades` | 324 | 884 | 221 |
| `get_holders` | 308 | 877 | 219 |
| `get_insider_activity` | 290 | 867 | 217 |
| `get_sec_filings` | 369 | 912 | 228 |
| `get_options` | 422 | 1,051 | 263 |
| `get_fund_data` | 531 | 1,080 | 270 |
| `get_sector` | 399 | 1,045 | 261 |
| `get_industry` | 327 | 924 | 231 |
| `get_market` | 501 | 1,016 | 254 |
| `screen` | 1,633 | 3,092 | 773 |
| `server_status` | 358 | 713 | 178 |
| **24 tools** | 12,535 | **27,959** | **6,990** |

The 7 prompts add 2,505 characters in `prompts/list`.

<!-- /tool-sizes -->

## What an answer costs

An answer costs only when the tool is called, and its size depends on the
symbol and on what Yahoo has that day. The table is a measurement and no
test checks its numbers: one call per tool on 2026-12-18, `get_calendar`
again on 2026-12-19 after `announced` was added, with the defaults
of every other argument, counted in characters of the text block a client
receives, the tokens estimated as above. `uv run python tests/smoke.py`
prints the same calls with today's numbers at its end, unless Yahoo held
the run off. A test only holds
that every tool has a row here and a call in the smoke run.

Each answer but that of `server_status` goes out twice, as that text block
and as `structuredContent`
(`_packed` in `tools/_base.py`), so the whole result is larger, 776
characters against the 321 of the text block for `get_calendar`. What of it
reaches the model is up to the client. Claude Desktop hands it the text.

| Tool | Call | Characters | Tokens, estimated |
|------|------|-----------:|------------------:|
| `search` | query "Microsoft" | 742 | 186 |
| `get_quote` | MSFT | 333 | 83 |
| `get_quotes` | MSFT, AAPL, SAP.DE, VWCE.DE, BTC-USD | 807 | 202 |
| `get_history` | MSFT | 4,018 | 1,004 |
| `get_history` | MSFT, period 1y | 47,738 | 11,934 |
| `get_company_info` | MSFT | 2,535 | 634 |
| `get_financials` | MSFT | 6,639 | 1,660 |
| `get_dividends` | KO | 14,171 | 3,543 |
| `get_news` | MSFT | 4,837 | 1,209 |
| `get_calendar` | MSFT | 321 | 80 |
| `get_shares` | MSFT | 2,889 | 722 |
| `get_recommendations` | MSFT | 427 | 107 |
| `get_earnings` | MSFT | 1,908 | 477 |
| `get_estimates` | MSFT | 2,838 | 710 |
| `get_upgrades_downgrades` | MSFT | 9,630 | 2,408 |
| `get_holders` | MSFT | 3,783 | 946 |
| `get_insider_activity` | MSFT | 13,862 | 3,466 |
| `get_sec_filings` | MSFT | 9,369 | 2,342 |
| `get_options` | MSFT, no expiration | 332 | 83 |
| `get_fund_data` | SPY | 1,811 | 453 |
| `get_sector` | technology | 5,146 | 1,286 |
| `get_industry` | semiconductors | 4,199 | 1,050 |
| `get_market` | US | 2,295 | 574 |
| `screen` | region us, dividend yield 3 to 4 | 7,440 | 1,860 |
| `server_status` | no arguments | 109 | 27 |
