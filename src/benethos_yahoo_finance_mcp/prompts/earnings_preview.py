"""What to expect from a company's next report."""

from __future__ import annotations

from ._base import RESOLVE, RULES, Prompt, Symbol


class EarningsPreview(Prompt):
    name = "earnings_preview"
    title = "Earnings preview"

    def render(self, symbol: Symbol) -> str:
        """What to expect from the next report of a company, and its record so far."""
        return f"""Prepare an earnings preview for {symbol}.

1. {RESOLVE.format(what=symbol)}
2. Call `get_calendar` for the next earnings date and the estimate ranges. \
When `Is Earnings Date Estimate` is true, name the date as estimated.
3. Call `get_earnings` with limit 5, for the coming report and the four before \
it, the year the history below covers, with the reported EPS against the \
estimate.
4. Call `get_estimates` for the EPS and revenue estimates and how they were \
revised.
5. Call `get_upgrades_downgrades` and keep the rating changes of the last 30 \
days.
6. Call `get_history` with period 1y and interval 1d.
7. Call `get_quote` for the last price and its 50- and 200-day averages.
8. Call `get_options` without an expiration. Yahoo has chains for US-listed \
instruments only. For any other listing the error says so: write that there \
is no option data for this listing and skip this step. Do not switch to \
another listing of the company on your own.

Pass `methodology` normalized to both `get_earnings` and `get_estimates`, so \
reported and expected EPS share one basis, and name the basis. When it comes \
back empty, use gaap for both and say so. These tools cover equities only. If \
the first one answers that {symbol} is an ETF, a fund or a cryptocurrency, \
stop there and say so.

Count beats and misses from `earnings_history`, which follows `methodology`. \
Its surprise is a fraction, 0.0359 is 3.59%. `earnings_dates` shows the same \
quarters on Yahoo's own basis with the surprise already in percent, 3.59 is \
3.59%. Take the dates from `earnings_dates` and the surprise from \
`earnings_history`, and never mix the two columns.

The row of `earnings_dates` for the coming report carries its time in \
`earnings_date`, in New York time for every listing. Convert it to the time of \
the listing's exchange and say whether that is before the open, during trading \
or after the close. It is Yahoo's time and often a placeholder outside the US, \
so name it as Yahoo's.

For each past report in `earnings_dates` that the history covers, take the \
report's date in the time of the listing's exchange. The reaction is the \
change from the last close before that day to the close of the session after \
it, in percent. These two sessions hold the reaction whether the report came \
before the open or after the close, and one of them is an ordinary day, say \
so once. A year of daily bars meets the cap of 250 rows, so `truncated` is \
set and a day or two at the start are missing. That is expected. A report \
the history does not reach has no reaction, name it.

From `expirations` take the first date after the report and call \
`get_options` with it. In `calls` and `puts` take the contract at the strike \
closest to `lastPrice` of `get_quote`. Add the last traded price of the call \
and of the put and divide by the share price. That is the move in either \
direction the market prices in until that expiration, in percent. Use the \
last traded price and name the day of the older of the two trades. Outside \
trading hours bid and ask come as zero and the implied volatility as a \
meaningless small number, so quote neither then and build no mid from a zero \
bid. Name the expiration and how many days after the report it lies. When \
that is more than 7 days, say that the figure covers the whole time until \
then and is not the move expected for the report alone. Put it beside the \
past reactions and draw no conclusion.

Then report the date of the next report and its time of day, the EPS and \
revenue expected for that quarter, how often the company beat or missed the \
estimate in the quarters returned and by how much, which way the estimates \
were revised over the last 7, 30 and 90 days, each recent rating change with \
the firm and the grades, a small table with a row per past report: its date, \
the surprise and the reaction, the move the options price in with its \
expiration, and where the price stands: `lastPrice` against \
`fiftyDayAverage` and `twoHundredDayAverage`, and its change over the last \
30 days from the history.

Build no scenarios and no expectation of your own for the reaction, the \
judgement is the person's.

{RULES}"""
