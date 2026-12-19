"""The prompts: what a client lists, what it renders, and what the text names.

A recipe names tools and fields in backticks. Nothing at runtime notices when
one of them is renamed, the model would simply be sent to a tool that is not
there, so every name is held here to what the server registers and returns.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import re
from pathlib import Path

import pytest
from mcp import MCPError
from mcp.client.client import Client
from mcp.types import INVALID_PARAMS

from benethos_yahoo_finance_mcp import formatting, prompts, yahoo
from benethos_yahoo_finance_mcp.server import build_server

SERVER = build_server()
PROMPTS = asyncio.run(SERVER.list_prompts())
TOOLS = {t.name: t for t in asyncio.run(SERVER.list_tools())}

# A field a recipe names, and where the server provides it: a parameter in a
# tool's input schema, or a key the yahoo function of that name builds.
PARAMETERS = {"methodology": ("get_earnings", "get_estimates")}
RESULT_KEYS = {
    "quoteType": yahoo.get_quote,
    "dividendYield": yahoo.get_company_info,
    "lastPrice": yahoo.get_quote,
    "fiftyDayAverage": yahoo.get_quote,
    "twoHundredDayAverage": yahoo.get_quote,
    "expirations": yahoo.get_options,
    "calls": yahoo.get_options,
    "puts": yahoo.get_options,
    "calendar": yahoo.get_calendar,
    "announced": yahoo.get_calendar,
    "ratio": yahoo.get_calendar,
    "percent": yahoo.get_calendar,
    "earnings_dates": yahoo.get_earnings,
    "earnings_date": yahoo.get_earnings,
    "earnings_history": yahoo.get_earnings,
    "truncated": yahoo.get_history,
    "not_found": yahoo.get_quotes,
    "recommendation_trend": yahoo.get_recommendations,
    "yearChange": yahoo.get_quote,
    "currency": yahoo.get_company_info,
    "financialCurrency": yahoo.get_company_info,
}
# A key of Yahoo's own that a tool passes through as it came, so it stands in
# no source here. The tool's description names it instead.
PASSED_KEYS = {
    "Is Earnings Date Estimate": "get_calendar",
    "DIVIDEND": "get_calendar",
    "SPLIT": "get_calendar",
    "STOCK_DIVIDEND": "get_calendar",
}


def _render(name: str, arguments: dict[str, str]) -> str:
    result = asyncio.run(SERVER.get_prompt(name, arguments))
    [message] = result.messages
    assert message.role == "user"
    return message.content.text


def _placeholders(name: str) -> str:
    """The text with every argument given, as the bundle manifest shows it."""
    prompt = next(p for p in PROMPTS if p.name == name)
    return _render(name, {a.name: f"${{arguments.{a.name}}}" for a in prompt.arguments})


# A number a recipe states, against the constant the tool holds it in. A
# prompt's text cannot take the number from the constant, so this ties them,
# as BOUNDS in test_server.py does for the tool descriptions.
PROMPT_BOUNDS = [
    ("asset_analysis", "the cap of {} rows", formatting.MAX_ROWS),
    ("earnings_preview", "the cap of {} rows", formatting.MAX_ROWS),
    ("find_symbol", "limit {}.", yahoo.SEARCH_MAX),
    ("dividend_calendar", "several calls of {} when", yahoo.QUOTES_MAX),
]


@pytest.mark.parametrize(("name", "text", "value"), PROMPT_BOUNDS)
def test_a_bound_in_a_recipe_is_the_one_the_tool_holds(name, text, value):
    assert text.format(value) in _placeholders(name)


def test_the_client_lists_seven_prompts_in_this_order():
    assert [p.name for p in PROMPTS] == [
        "asset_analysis",
        "compare",
        "earnings_preview",
        "event_calendar",
        "etf_profile",
        "dividend_calendar",
        "find_symbol",
    ]


def test_each_prompt_sits_in_the_module_of_its_name():
    """One module per prompt, so a module whose prompt was never registered
    shows here."""
    folder = Path(prompts.__file__).parent
    modules = {p.stem for p in folder.glob("*.py") if not p.stem.startswith("_")}
    assert modules == {p.name for p in PROMPTS}


def test_each_has_a_title_and_a_one_line_description():
    titles = [p.title for p in PROMPTS]
    assert all(titles) and len(set(titles)) == len(titles)
    for prompt in PROMPTS:
        assert prompt.description and "\n" not in prompt.description


def test_each_argument_is_described_and_only_the_first_is_required():
    for prompt in PROMPTS:
        assert all(a.description for a in prompt.arguments), prompt.name
        assert [a.required for a in prompt.arguments] == [True] + [False] * (
            len(prompt.arguments) - 1
        ), prompt.name


@pytest.mark.parametrize("prompt", PROMPTS, ids=lambda p: p.name)
def test_every_name_in_backticks_is_a_tool_or_a_field_it_has(prompt):
    named = set(re.findall(r"`([^`]+)`", _placeholders(prompt.name)))
    unknown = named - set(TOOLS) - set(PARAMETERS) - set(RESULT_KEYS) - set(PASSED_KEYS)
    assert not unknown


@pytest.mark.parametrize("field", sorted(PARAMETERS))
def test_a_parameter_a_recipe_names_is_in_those_tools_schemas(field):
    for tool in PARAMETERS[field]:
        assert field in TOOLS[tool].input_schema["properties"], tool


@pytest.mark.parametrize("field", sorted(PASSED_KEYS))
def test_a_passed_key_a_recipe_names_is_in_that_tools_description(field):
    assert f"`{field}`" in TOOLS[PASSED_KEYS[field]].description


@pytest.mark.parametrize(
    ("name", "sentence"),
    [
        ("event_calendar", "`Is Earnings Date Estimate` true means the report date"),
        ("earnings_preview", "When `Is Earnings Date Estimate` is true, name the date"),
        ("asset_analysis", "as estimated when `Is Earnings Date Estimate` is true"),
    ],
)
def test_a_recipe_names_an_estimated_report_date_as_such(name, sentence):
    assert sentence in _placeholders(name)


@pytest.mark.parametrize("field", sorted(RESULT_KEYS))
def test_a_result_key_a_recipe_names_is_built_where_it_says(field):
    source = inspect.getsource(inspect.getmodule(RESULT_KEYS[field]))
    assert f'"{field}"' in source


@pytest.mark.parametrize(
    "name",
    ["asset_analysis", "compare", "earnings_preview", "event_calendar", "etf_profile"],
)
def test_every_data_recipe_ends_with_the_rules(name):
    text = _placeholders(name)
    assert text.endswith("give no buy, sell or hold recommendation.")
    assert "never converted" in text and "GBp" in text
    assert "statement figures are in `financialCurrency`" in text
    assert "Every price and figure" not in text
    # A London ETF can be quoted in pounds or dollars, CSPX.L is in USD, so
    # the unit goes by the currency, not by the exchange.
    assert "A price in GBp, ZAc or ILA is in hundredths of GBP, ZAR or ILS" in text
    assert "one in KWF in thousandths of KWD" in text
    assert "London listings are in pence" not in text


def test_the_etf_profile_asks_for_a_fund_and_computes_the_one_year_return():
    prompt = next(p for p in PROMPTS if p.name == "etf_profile")
    [symbol] = prompt.arguments
    assert symbol.description == (
        "Yahoo ticker of a fund or ETF such as SPY, an ISIN, or a fund name."
    )
    text = _placeholders("etf_profile")
    assert "The one-year return is never reported, so always compute it." in text
    assert "`yearChange` of `get_quote` is the price alone without" in text


def test_the_asset_analysis_leaves_price_to_sales_out_across_currencies():
    text = _placeholders("asset_analysis")
    assert "When it differs from `currency`, name both and leave price to" in text
    assert "check the scale before dividing" not in text


def test_the_arguments_land_in_the_text():
    text = _render("compare", {"symbols": "SAP.DE, MSFT", "period": "3mo"})
    assert text.startswith("Compare these instruments: SAP.DE, MSFT\nPeriod: 3mo ")


def _cases(prompt):
    """Arguments as a client sends them: the optional ones left out, empty,
    and filled in, the required ones always filled in."""
    required = {a.name: f"<{a.name}>" for a in prompt.arguments if a.required}
    optional = [a.name for a in prompt.arguments if not a.required]
    yield required
    yield {**required, **{n: "" for n in optional}}
    yield {**required, **{n: f"<{n}>" for n in optional}}


@pytest.mark.parametrize("prompt", PROMPTS, ids=lambda p: p.name)
def test_the_text_is_the_template_with_the_arguments_put_in(prompt):
    """The manifest's text with the arguments put in, an empty or missing one
    as "", is what the server sends. So no default and no condition may change
    the text, and a client that checks prompts this way finds them equal.
    Claude Desktop keeps the placeholder of an argument left empty instead,
    which no text can match, and the bundles turn its check off (CONCEPT §7a)."""
    template = _placeholders(prompt.name)
    for arguments in _cases(prompt):
        expected = template
        for argument in prompt.arguments:
            value = arguments.get(argument.name, "")
            expected = expected.replace(f"${{arguments.{argument.name}}}", value)
        assert _render(prompt.name, arguments) == expected, arguments


def test_an_optional_argument_defaults_to_empty_and_the_text_says_what_that_means():
    for prompt in PROMPTS:
        for argument in prompt.arguments:
            if not argument.required:
                assert "empty" in argument.description, (prompt.name, argument.name)
    assert "(one year, 1y, when empty)" in _render("compare", {"symbols": "SAP.DE"})
    assert "(none when empty)" in _render("find_symbol", {"query": "Siemens"})
    assert "(90 days when empty)" in _render("event_calendar", {"symbols": "SAP.DE"})


def test_the_event_calendar_drops_a_past_ex_date_and_names_no_amount():
    """Yahoo keeps the last ex-dividend date until the next is set, and its
    calendar carries no amount, so the text has to say both."""
    text = _placeholders("event_calendar")
    assert "One before today is the last one, not the next" in text
    assert "The calendar carries no dividend amount. Name none." in text
    assert "names no currency for it, so add none" in text
    assert "estimate with its currency" not in text


def test_two_prompts_read_what_get_calendar_lists_as_announced():
    """`announced` names splits and stock dividends the calendar does not,
    and a dividend there carries no amount either."""
    text = _placeholders("event_calendar")
    assert "`announced`" in text
    assert "split, stock dividend" in text
    assert "carries no amount either" in text
    assert "`announced`" in _placeholders("asset_analysis")


def test_the_earnings_preview_names_the_unit_of_each_surprise():
    """`get_earnings` gives one quarter's surprise twice, as a fraction in
    the history and in percent in the calendar."""
    text = _placeholders("earnings_preview")
    assert "0.0359 is 3.59%" in text
    assert "never mix the two columns" in text


def test_the_earnings_preview_converts_the_time_of_the_report():
    """Yahoo gives the time in New York time for a European listing too."""
    text = _placeholders("earnings_preview")
    assert "in New York time for every listing" in text
    assert "the date of the next report and its time of day" in text


def test_the_earnings_preview_measures_each_reaction_over_two_sessions():
    """The time is unreliable outside the US, the two sessions hold the
    reaction either way, and a year of daily bars is always cut."""
    text = _placeholders("earnings_preview")
    assert "to the close of the session after it" in text
    assert "`truncated` is set" in text and "That is expected." in text
    assert "Call `get_earnings` with limit 5" in text


def test_the_earnings_preview_prices_the_move_from_us_options_only():
    """Yahoo has no chain outside the US, and the first expiration after a
    report can lie weeks after it."""
    text = _placeholders("earnings_preview")
    assert "US-listed instruments only" in text
    assert "Do not switch to another listing" in text
    assert "more than 7 days" in text


def test_the_earnings_preview_leaves_the_expectation_to_the_person():
    text = _placeholders("earnings_preview")
    assert "`lastPrice` against `fiftyDayAverage` and `twoHundredDayAverage`" in text
    assert "Build no scenarios and no expectation of your own" in text


def test_find_symbol_searches_an_isin_once_more_by_its_name():
    """Yahoo answers an ISIN with one listing, not with all of them."""
    text = _placeholders("find_symbol")
    assert "returns one listing only" in text
    assert "once more with the full name" in text
    assert "often has a listing on many exchanges" not in text


def test_find_symbol_shows_the_currency_of_each_listing():
    """`search` has none, `get_quotes` has it for all matches in one call."""
    text = _placeholders("find_symbol")
    assert "Call `get_quotes` once with all matches" in text
    assert "symbol, name, exchange, type and currency" in text
    assert "WKNs resolve nowhere" in text
    assert text.endswith("never build one by adding an exchange suffix.")


def test_the_asset_analysis_explains_the_cut_year_and_where_the_averages_are():
    text = _placeholders("asset_analysis")
    assert "`truncated` is set" in text
    assert "That is expected and no gap." in text
    assert "`twoHundredDayAverage` of `get_quote`" in text


def test_the_asset_analysis_has_a_branch_for_every_quote_type():
    """A coin needs weekly bars for its year, a price in pence goes with a
    market cap in pounds, and an index, a currency or a future has no
    valuation at all."""
    text = _placeholders("asset_analysis")
    assert (
        "For CRYPTOCURRENCY call `get_history` with period 1y and interval 1wk" in text
    )
    assert "A price in a subunit goes with a market cap in the main unit" in text
    assert "GBp, ZAc or ILA by 100 and one in KWF by 1000" in text
    assert "INDEX, CURRENCY or FUTURE" in text


def test_compare_names_the_unit_of_the_dividend_yield():
    """It comes in percent, while the fund figures of `get_fund_data` are
    fractions, and a fund has neither a market cap nor a P/E of its own."""
    text = _placeholders("compare")
    assert "0.84 is 0.84%" in text
    assert "An ETF or a fund has no market cap" in text


def test_the_etf_profile_computes_every_missing_return_and_names_gaps():
    """European ETFs often lack the year to date, the size and the costs."""
    text = _placeholders("etf_profile")
    assert "the year to date from the last close of the previous year" in text
    assert "Name each one that is" in text


def test_the_etf_profile_tells_a_distributing_fund_from_an_accumulating_one():
    text = _placeholders("etf_profile")
    assert "Call `get_dividends`" in text
    assert "accumulates or Yahoo has none" in text
    unchanged = "do not call `get_financials`, `get_earnings` or `get_recommendations`"
    assert unchanged in text


def test_the_etf_profile_resolves_a_name_and_not_a_company():
    """A fund has a name, no company, so the first step says a name."""
    text = _placeholders("etf_profile")
    assert "is a name rather than a ticker" in text
    assert "company name" not in text


def test_a_missing_required_argument_is_refused():
    with pytest.raises(MCPError) as refused:
        asyncio.run(SERVER.get_prompt("asset_analysis", {}))
    assert refused.value.code == INVALID_PARAMS


# Invented, in the shape of what a person pastes: an account and share counts.
SENTINEL = "ACCOUNT-DE00-0000 SENTINEL.DE:50"


@pytest.mark.parametrize("mode", ["legacy", "auto"])
@pytest.mark.parametrize(
    "name,arguments",
    [
        ("dividend_calendar", {"positions": "SAP.DE:1", "account": SENTINEL}),
        # A misnamed argument: pydantic's "missing" error carries every argument.
        ("dividend_calendar", {"holdings": SENTINEL}),
        ("x\nFORGED line\x1b[31m", {}),
    ],
    ids=["undeclared", "misnamed", "unknown-prompt"],
)
def test_a_refused_prompt_writes_none_of_its_input_to_the_log(
    caplog, capfd, mode, name, arguments
):
    """The SDK logged the error with its text, the values of the arguments
    included, and a client could forge a line with the name (CONCEPT §4)."""

    async def ask() -> MCPError:
        async with Client(build_server(), mode=mode) as client:
            with pytest.raises(MCPError) as refused:
                await client.get_prompt(name, arguments)
            return refused.value

    with caplog.at_level(logging.DEBUG):
        refused = asyncio.run(ask())
    assert refused.code == INVALID_PARAMS
    assert "SENTINEL" not in refused.message and "FORGED" not in refused.message
    logged = caplog.text + capfd.readouterr().err
    for leak in ("SENTINEL", "ACCOUNT-DE00", "FORGED", "\x1b"):
        assert leak not in logged


def test_the_dividend_calendar_ends_with_its_own_rules():
    """It converts on purpose, so the rule that nothing is converted is not its."""
    text = _placeholders("dividend_calendar")
    assert text.endswith("Give no buy, sell or hold recommendation and no tax advice.")
    assert "never converted" not in text
    assert "but the instrument, to no tool." in text


def test_the_dividend_calendar_divides_an_amount_in_a_subunit():
    text = _placeholders("dividend_calendar")
    assert "An amount in GBp, ZAc or ILA is in hundredths" in text
    assert "and one in KWF by 1000" in text


def test_the_dividend_calendar_defaults_to_this_year_in_euros():
    text = _render("dividend_calendar", {"positions": "SAP.DE:50"})
    assert text.startswith(
        "Build a dividend calendar from these positions: SAP.DE:50\n"
        "Year:  (the current year when empty)\n"
        "Currency:  (EUR when empty)\n"
    )


def test_the_dividend_calendar_asks_for_currencies_and_rates_in_batches():
    """One `get_quote` per listing and per rate came close to Yahoo's rate
    limit for a portfolio of twenty."""
    text = _placeholders("dividend_calendar")
    assert "`get_quote`" not in text
    assert "`get_quotes` once with all positions" in text
    assert "several calls of 50" in text


def test_share_counts_reach_no_log_line(caplog):
    """CONCEPT §7a promises it, and the SDK logs at debug level too."""
    caplog.set_level(logging.DEBUG)
    _render("dividend_calendar", {"positions": "SAP.DE:4711", "year": "2027"})
    assert "4711" not in caplog.text


def test_a_pasted_bank_export_arrives_as_it_was_pasted():
    """Rows with tabs and line breaks, decimal commas and an account number."""
    rows = (
        "Account\tShares\tWKN\tISIN\n"
        "123 4567890\t1,5\tA0RPWH\tIE00B4L5Y983\n"
        "123 4567890\t12,25\tA2PKXG\tIE00BK5BQT80"
    )
    text = _render("dividend_calendar", {"positions": rows})
    assert rows in text
    assert "an account number above all" in text


def test_asset_analysis_asks_weekly_bars_for_a_coin():
    """A coin trades every day: a year of daily bars is about 366 rows, and the
    cap of 250 cut four months, which the text called a day or two."""
    text = _placeholders("asset_analysis")
    crypto = text[text.index("For CRYPTOCURRENCY") : text.index("For any other")]
    assert "`get_history` with period 1y and interval 1wk" in crypto
    assert "a day or two at the start are missing" in text
    assert "For a stock or a fund a year of daily bars meets the cap" in text


# The currencies Yahoo quotes in a subunit, which every text that names one
# names together, so a fifth added to one text cannot leave the others behind.
SUBUNITS = ("GBp", "ZAc", "ILA", "KWF")


def test_every_text_that_names_a_subunit_names_all_of_them():
    """The instructions, the tool descriptions and the prompts each state the
    rule on their own, and each was tested only on its own sentence."""
    texts = [("instructions", SERVER.instructions or "")]
    texts += [(t.name, t.description or "") for t in asyncio.run(SERVER.list_tools())]
    texts += [(p.name, _placeholders(p.name)) for p in PROMPTS]
    short = [
        (name, [unit for unit in SUBUNITS if unit not in text])
        for name, text in texts
        if any(unit in text for unit in SUBUNITS)
        and not all(unit in text for unit in SUBUNITS)
    ]
    # find_symbol names the pence of a London listing as an example of two
    # listings of one company, not as the rule.
    assert short in ([], [("find_symbol", ["ZAc", "ILA", "KWF"])]), short
    assert len([n for n, text in texts if all(u in text for u in SUBUNITS)]) >= 4
