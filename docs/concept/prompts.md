# Concept: prompts

Part of the [concept](../CONCEPT.md): section 7a.

## 7a. Prompts

Seven prompts in `prompts/` are recipes a person picks in the client, Claude
Desktop under "+", Connectors, Add from and the server's name, Claude Code as
a slash command. Each returns one user message that names the tools to call,
in which order, and the traps of the data to mind. A prompt asks Yahoo
nothing and writes no log line, the tool calls it leads to write theirs. The
five data recipes end with the same rules: currencies are never converted,
statement figures are in `financialCurrency` of `get_company_info`, a price
in GBp, ZAc or ILA is in hundredths of the main unit and one in KWF
in thousandths, the data may be
delayed, a missing figure is named, and no buy, sell or hold
recommendation is given. Judging an instrument is left to the person, in
line with the read-only scope of §2.

`dividend_calendar` is the one recipe that converts and forecasts. It
converts every amount to one currency and forecasts the coming months by
fixed rules: the
pay date from the gap `get_calendar` reports or else 14 days and marked
estimated, the payments of the last 365 days recurring without growth,
gross amounts, and every gap listed. The gap counts only when it is 0 to
70 days, and a month that appears twice in the basis keeps the later
payment. Months before the current one show what was paid, at today's
share count. An amount without an exchange rate stays in its own currency
and out of the total, each payment is rounded to cents before the sum, and
one of at least one and a half times the position's median is named as a
possible special dividend. An entry without a share count is a watch item,
shown per share and left out of the totals. It is the only prompt that takes
personal data, the share count of each position. **The share counts reach
this server** as part of the `positions` argument, and with the HTTP
transports that means the machine that hosts it. The server puts them into
the text and nowhere else: no tool receives them, Yahoo never sees them, and
no log line carries them (a test renders the prompt with a count and looks
for it in every log record). That holds for a request the server refuses as
well, an unknown prompt or a misnamed or undeclared argument: the SDK logged
its error with the values of every argument, so the server answers it with
a fixed `INVALID_PARAMS` error instead, which carries none of the input and
reaches no log. The text tells the model to pass them to no tool. The
instruments themselves go to Yahoo like any symbol, into the cache when it
is on, and into the log line of each call. Only the share counts and the
other pasted columns stay in the text.
`positions` takes any form a model can read, `SAP.DE:50`, `50x
IE00B3RBWM25` or rows pasted from a bank export with columns of their own,
decimal commas included. Whatever else such rows carry, an account number
for one, reaches the server the same way, so the text tells the model to
ignore every column but the instrument and the count, and the README asks
the person to leave the account number out.

| Prompt | Arguments | Tools it chains |
|--------|-----------|-----------------|
| `asset_analysis` | `symbol` | `get_quote`, then by `quoteType` for a stock `get_company_info`, `get_recommendations`, `get_calendar` (a split or stock dividend in its `announced` named with the date), `get_shares`, `get_financials` (annual income), `get_news` and `get_history` 1y in one block, for a fund `get_fund_data` and `get_history`, for crypto `get_history` 1y in weekly bars, since a year of daily ones runs past the cap, for an index, a currency or a future `get_history` only. Own calculations: distance to every target, share count implied by the market cap against the diluted average shares of the last annual report, a multi-year table, price to sales for a loss where the statements are in the price's currency, and the price against its 50- and 200-day averages with the deepest drawdown of the year. The next report date is named as estimated where Yahoo only estimates it |
| `compare` | `symbols` (comma-separated), `period` (empty: 1y) | `get_quotes`, `get_history` and `get_company_info` for each, the history in daily bars up to 6mo and weekly beyond, so a series stays under the cap |
| `earnings_preview` | `symbol` | `get_calendar` (its date named as estimated where Yahoo only estimates it), `get_earnings` (limit 5, the year the history covers), `get_estimates` (one `methodology` for both), `get_upgrades_downgrades`, `get_history` 1y, `get_quote`, `get_options` (US listings only). Beats and misses counted from `earnings_history`, the time of the next report converted from New York time, the reaction to each past report from the close before its day to the close of the session after, the move the options price in from the call and the put closest to the money at the first expiration after the report, the price against its 50- and 200-day averages and over 30 days. No scenarios and no expectation of its own |
| `event_calendar` | `symbols` (comma-separated), `horizon` (empty: 90 days) | `get_calendar` for each, a report date named as estimated where Yahoo only estimates it, the splits and stock dividends of its `announced` as events of their own, `get_earnings` for a report within 14 days, for its time of day. A past ex-dividend date stays out, no amount is named |
| `etf_profile` | `symbol` | `get_fund_data`, `get_quote`, `get_history` 5y monthly for the one-year return and any other missing, `get_dividends` for whether it distributes and its trailing yield |
| `dividend_calendar` | `positions` (any form, symbol and share count each), `year` (empty: the current one), `currency` (empty: EUR) | `get_dividends` each, `get_calendar` for single stocks, `get_quotes` once for every listing's currency and once for the exchange rates, in calls of 50 |
| `find_symbol` | `query`, `exchange` (empty: the home exchange) | `search` with limit 25, for an ISIN once more by the name of its one match, `get_quotes` once for the currency of every listing, a WKN named as unresolvable |

Each recipe resolves a name through `search` first. Every argument is
a string, as MCP prompt arguments are. Each prompt has a short title as
well, "Asset analysis" for `asset_analysis` say, which a client shows a
person in place of the name, and the table above is the order a client
lists them in. A year of daily bars meets the cap of 250 rows, so
`asset_analysis` and `earnings_preview` tell the model that `truncated` is
then set and a missing day or two at the start is no gap. `tests/test_prompts.py` checks every
tool and field a recipe names against what the server registers and returns,
and the bundle manifest lists the prompts with their text (see
`tests/test_mcpb.py`).

**Every prompt is a plain template.** Each argument goes into the text as it
came, an optional one defaults to `""`, and the text says in words what an
empty one means (`Period:  (one year, 1y, when empty)`). No condition picks
another sentence and no default stands in for an empty value, so the
manifest's text with the arguments put in, an empty one as `""`, is exactly
what the server sends. `tests/test_prompts.py` renders every prompt with its
optional arguments left out, empty and filled in, and compares each with its
template.

**Both bundles set `prompts_generated` and `tools_generated`,** because of
how Claude Desktop treats the manifest's prompts. Measured on 2026-11-11 with
Claude Desktop 5.1231.2 on Windows from its logs, first on another MCP server
with three bundles that differed only in the manifest, then on this server's
pinned bundle:

- The "+" menu lists every prompt the server offers, declared or not.
- Without `prompts_generated`, a prompt the manifest does not declare is
  refused when it is attached ("Failed to attach prompt").
- A declared prompt is checked against its text in the manifest, with the
  arguments put in, and a text that differs is refused "to prevent potential
  prompt injection". An optional argument left empty in Desktop's form is
  not sent, and its placeholder stays in the text Desktop expects. On this
  bundle `dividend_calendar` with `year` and `currency` empty was refused:
  expected 3382 characters, got 3344, the 38 of `${arguments.year}` and
  `${arguments.currency}`. No text a server sends can match that, so every
  prompt with an optional argument fails the check whenever one stays empty.
- With `prompts_generated: true` nothing is checked, declared or not. Desktop
  logs "skipping prompt verification" when the extension starts, and on
  this bundle the same `dividend_calendar` with `year` and `currency` empty
  was attached.

The pinned bundle therefore lists its prompts, for display, and sets the
flag. Its code ships in the same file as its manifest, and no prompt carries
data from Yahoo, so the check would guard little here. It sets
`tools_generated` too, which changes nothing measured for a bundle whose
tools ship with its code, so that both bundles carry the same flags.
Running the server from a checkout carries no manifest and shows none of
this.

`asset_analysis` takes from a careful analysis what checks and calculates
and leaves out what judges: an outlook by horizon and a case for or
against. Its share count check compares the count behind the market cap
with the diluted average shares of the last annual report, since every other
count the tools return is the same one (§12). A year of buybacks or issues
moves the two a few percent apart, so it speaks up past ten percent only.

A prompt is started by the person. The model cannot call one and does not
see the list, so nothing a recipe says reaches a conversation in which it
was not picked. That is why the rules that must always hold stay in the tool
descriptions and parameters (§7), and a recipe only adds an order and a
check on top. The texts are English, the answer follows the language the
person adds to the message.
