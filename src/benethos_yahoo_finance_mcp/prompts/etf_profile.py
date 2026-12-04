"""What a fund or ETF holds, costs and returned."""

from __future__ import annotations

from ._base import RESOLVE, RULES, Prompt, Symbol


class EtfProfile(Prompt):
    name = "etf_profile"
    title = "ETF profile"

    def render(self, symbol: Symbol) -> str:
        """What a fund or ETF holds, what it costs and how it did."""
        return f"""Profile the fund or ETF {symbol}.

1. {RESOLVE.format(what=symbol)}
2. Call `get_fund_data`. If it answers that {symbol} is not a fund, stop there \
and say so.
3. Call `get_quote` for the last price and its currency.
4. When a return is missing, which is common for European ETFs, call \
`get_history` with period 5y and interval 1mo and compute it from the closes, \
which are adjusted for distributions: the year to date from the last close of \
the previous year, one year, and three and five years annualised. A fund \
younger than the period has no such return, say so. Mark every computed \
figure as computed, not reported.
5. Call `get_dividends`. Payments in the last 12 months make the fund a \
distributing one: name their number and their sum per share, and the sum \
divided by the last price as the trailing distribution yield. No payment means \
it accumulates or Yahoo has none, say both.

Then report what the fund invests in and who runs it, the expense ratio against \
the category average, the total assets, the return year to date and over one, \
three and five years, whether it distributes and how much, the ten largest \
holdings with their weights, and the largest sector and asset-class weights. \
The expense ratio, the category average and \
the total assets are often missing for European ETFs. Name each one that is, \
and compare with the category only where both are there. Ratios and returns \
arrive as fractions, 0.0007 is 0.07%. A fund has no statements, earnings or \
analyst coverage, so do not call `get_financials`, `get_earnings` or \
`get_recommendations`.

{RULES}"""
