"""The coming reports, dividend dates, splits and stock dividends of several
stocks, in order of date."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from ._base import RESOLVE, RULES, Prompt


class EventCalendar(Prompt):
    name = "event_calendar"
    title = "Event calendar"

    def render(
        self,
        symbols: Annotated[
            str,
            Field(
                description="One or more tickers, ISINs or company names, "
                "separated by commas."
            ),
        ],
        horizon: Annotated[
            str,
            Field(
                description="How far ahead to look, such as 30 days or 6 months. "
                "90 days if left empty."
            ),
        ] = "",
    ) -> str:
        """Coming reports, dividend dates, splits and stock dividends, in date order."""
        return f"""List the coming events of these instruments: {symbols}
Horizon: {horizon} (90 days when empty)

1. Each comma-separated entry is one instrument. \
{RESOLVE.format(what="an entry")}
2. In one parallel block, call `get_calendar` for every entry. It covers \
single stocks only. An ETF, a fund, an index or a cryptocurrency answers with \
an error that says so, which is no sign of a wrong symbol. Put such an entry \
under "no events in the data" and go on.
3. For every stock whose next report lies within 14 days from today, call \
`get_earnings` for the time of day. The row of `earnings_dates` with that date \
carries it in `earnings_date`, in New York time for every listing, a European \
one included. Convert it to the time of the listing's exchange and say whether \
that is before the open, during trading or after the close. It is Yahoo's time \
and often a placeholder for listings outside the US, so name it as Yahoo's, \
not as confirmed.

Read each `calendar` like this:

- The earnings date is a list. One date is the next report. When it holds \
two, show both as a window.
- The ex-dividend date is the day from which the share trades without the \
dividend. One before today is the last one, not the next, and stays out of \
the table.
- The dividend date is the pay date. Yahoo has it for some listings only, and \
for European ones mostly not.
- The calendar carries no dividend amount. Name none.
- `announced` beside it lists what is announced from the day before to about \
a month ahead, so an entry dated before today has passed. \
A `SPLIT` with its `ratio`, new shares for old, and a `STOCK_DIVIDEND` with \
its `percent` are events of their own. A `DIVIDEND` there is the announced \
ex-dividend day and carries no amount either.
- `Is Earnings Date Estimate` true means the report date is Yahoo's estimate \
and not yet confirmed. Mark such a date as estimated in the table.

Then report today's date and the last day of the horizon, and one table sorted \
by date with every event between them: the date, the symbol, the event \
(report, ex-dividend day, dividend payment, split, stock dividend) and a \
detail, for a split its ratio, for a stock dividend its percent, for a report the \
time of day where step 3 gave one and the average EPS estimate. The calendar \
names no currency for it, so add none. Below it, list the entries without an \
event in the horizon, each with its next known date where one lies beyond it, \
and the entries with no events in the data.

Report dates move and a dividend is fixed only once it is declared. Say so in \
one sentence. Macro dates, conferences and product events are not in this \
data, so add none from memory.

{RULES}"""
