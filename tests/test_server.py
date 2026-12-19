"""Tests for tool registration and the generated MCP schema (offline)."""

from __future__ import annotations

import asyncio
import inspect
import re
import subprocess
import sys

import pytest

from benethos_yahoo_finance_mcp import formatting, yahoo

EXPECTED_TOOLS = {
    "search",
    "get_quote",
    "get_quotes",
    "get_history",
    "get_company_info",
    "get_financials",
    "get_dividends",
    "get_news",
    "get_recommendations",
    "get_options",
    "get_earnings",
    "get_estimates",
    "get_upgrades_downgrades",
    "get_holders",
    "get_insider_activity",
    "get_sec_filings",
    "get_calendar",
    "get_shares",
    "get_fund_data",
    "get_sector",
    "get_industry",
    "get_market",
    "screen",
    "server_status",
}


def _list_tools(server):
    return asyncio.run(server.list_tools())


def test_all_expected_tools_are_registered(server):
    names = {t.name for t in _list_tools(server)}
    assert names == EXPECTED_TOOLS


def test_search_is_listed_first(server):
    """A name has to be resolved before anything else can use it."""
    assert _list_tools(server)[0].name == "search"


def test_every_tool_has_a_description(server):
    for tool in _list_tools(server):
        assert tool.description and tool.description.strip(), tool.name


def test_every_description_goes_out_without_the_docstring_indentation(server):
    """Before Python 3.13 a docstring keeps the indentation of each line
    after the first, and 3.13 on keeps the line end before the closing
    quotes. The description is the same text on every version."""
    for tool in _list_tools(server):
        assert tool.description == inspect.cleandoc(tool.description), tool.name


def test_every_parameter_has_a_description(server):
    for tool in _list_tools(server):
        props = (tool.input_schema or {}).get("properties", {})
        assert props, f"{tool.name} has no parameters in its schema"
        for param, spec in props.items():
            assert spec.get("description"), f"{tool.name}.{param} missing description"


def _fresh(code: str) -> list[str]:
    """Run ``code`` in a fresh interpreter, whose root logger pytest has not touched."""
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    return out.stdout.split()


def test_root_logging_is_ours_not_the_sdks():
    """One plain handler on stderr, not the RichHandler the SDK installs."""
    code = (
        "import logging, sys; "
        "from benethos_yahoo_finance_mcp import cli, transport; "
        "transport.run_stdio = lambda server, settings: None; "
        "cli.main([]); "
        "h = logging.getLogger().handlers; "
        "print(len(h), isinstance(h[0], logging.StreamHandler), "
        "h[0].stream is sys.stderr)"
    )
    assert _fresh(code) == ["1", "True", "True"]


def test_building_a_server_leaves_the_root_logger_alone():
    """Left at its default, the SDK's constructor calls basicConfig with a
    RichHandler. A server built before the log is set up, or by a program
    that logs nowhere, would get Rich's layout for every line after it.
    """
    code = (
        "import logging; "
        "from benethos_yahoo_finance_mcp.server import build_server; "
        "build_server(); "
        "root = logging.getLogger(); "
        "print(len(root.handlers), logging.getLevelName(root.level))"
    )
    assert _fresh(code) == ["0", "WARNING"]


def test_a_deprecation_the_sdk_announces_fails_the_suite():
    """Registering the tools and prompts warns where the SDK is about to
    drop something they use, and nothing else would notice (pyproject.toml,
    ``filterwarnings``)."""
    import warnings

    from mcp import MCPDeprecationWarning

    with pytest.raises(MCPDeprecationWarning):
        warnings.warn("going away", MCPDeprecationWarning, stacklevel=1)


def test_importing_the_package_configures_no_logging():
    code = (
        "import logging; "
        "import benethos_yahoo_finance_mcp.cli, benethos_yahoo_finance_mcp.server; "
        "print(len(logging.getLogger().handlers))"
    )
    assert _fresh(code) == ["0"]


def test_every_tool_is_annotated_read_only_and_open_world(server):
    """Clients read these hints, for example to skip a confirmation prompt.

    ``server_status`` asks Yahoo nothing, so it is the one closed-world tool.
    """
    tools = asyncio.run(server.list_tools())
    for tool in tools:
        dumped = tool.model_dump(by_alias=True, exclude_none=True)
        assert dumped.get("annotations") == {
            "readOnlyHint": True,
            "openWorldHint": tool.name != "server_status",
        }, tool.name


def test_every_tool_has_a_title_of_its_own(server):
    """A client shows the title to a person, two alike could not be told apart."""
    titles = [tool.title for tool in asyncio.run(server.list_tools())]
    assert all(titles), titles
    assert len(set(titles)) == len(titles), titles


def _titles_in(schema: object) -> list[str]:
    """Every ``title`` key a schema carries, property names left out."""
    if isinstance(schema, list):
        return [t for item in schema for t in _titles_in(item)]
    if not isinstance(schema, dict):
        return []
    found = []
    for key, value in schema.items():
        if key == "title":
            found.append(str(value))
        elif key in ("properties", "$defs"):
            found.extend(t for sub in value.values() for t in _titles_in(sub))
        else:
            found.extend(_titles_in(value))
    return found


def test_the_schemas_carry_no_titles(server):
    """pydantic names every model and field, and no client reads those names.

    The SDK leaves out the titles it generates. A model of this server's own
    drops its title itself, as ``ScreenFilter`` does, and a new one that
    does not turns this red.
    """
    for tool in asyncio.run(server.list_tools()):
        assert _titles_in(tool.input_schema) == [], tool.name
        assert _titles_in(tool.output_schema) == [], tool.name


# A bound a tool states in prose the model reads, and in the ``le`` of a
# parameter where it has one, against the constant the yahoo function holds.
# A docstring cannot take the number from the constant, so this ties them.
BOUNDS = [
    ("search", "limit", "(1-{})", yahoo.SEARCH_MAX),
    ("get_news", "limit", "1-{})", yahoo.NEWS_MAX),
    ("get_earnings", "limit", None, yahoo.EARNINGS_MAX),
    ("get_sec_filings", "limit", None, yahoo.FILINGS_MAX),
    ("screen", "limit", None, yahoo.SCREEN_MAX),
    ("get_upgrades_downgrades", "limit", None, yahoo.CHANGES_MAX),
    ("get_holders", "limit", None, yahoo.HOLDERS_MAX),
    ("get_insider_activity", "limit", None, yahoo.INSIDER_MAX),
    ("get_fund_data", "limit", None, yahoo.HOLDINGS_MAX),
    ("get_sector", "limit", None, yahoo.COMPANIES_MAX),
    ("get_industry", "limit", None, yahoo.COMPANIES_MAX),
    ("get_shares", "limit", None, yahoo.SHARES_MAX),
    ("screen", "offset", None, yahoo.OFFSET_MAX),
    ("get_quotes", None, "more than {} were passed", yahoo.QUOTES_MAX),
    ("get_history", None, "the most recent {} rows", formatting.MAX_ROWS),
    ("get_dividends", None, "most recent {} of each", formatting.MAX_ROWS),
    ("get_options", None, "up to {} strikes", yahoo.STRIKES_MAX),
]


@pytest.mark.parametrize(("tool", "param", "text", "value"), BOUNDS)
def test_a_bound_is_stated_as_the_yahoo_function_holds_it(
    server, tool, param, text, value
):
    [listed] = [t for t in _list_tools(server) if t.name == tool]
    if text:
        assert text.format(value) in listed.description
    if param:
        assert listed.input_schema["properties"][param]["maximum"] == value


# A closed set of values a parameter's description lists, against the constant
# the yahoo function checks them with.
CLOSED_SETS = [
    ("get_earnings", "methodology", yahoo.EPS_METHODOLOGIES),
    ("get_estimates", "methodology", yahoo.EPS_METHODOLOGIES),
    ("get_history", "interval", yahoo.INTERVALS),
    ("get_history", "period", yahoo.PERIODS),
    ("get_sector", "key", yahoo.SECTOR_KEYS),
    ("get_market", "key", yahoo.MARKET_KEYS),
]


@pytest.mark.parametrize(("tool", "param", "values"), CLOSED_SETS)
def test_a_description_names_every_value_of_its_closed_set(server, tool, param, values):
    [listed] = [t for t in _list_tools(server) if t.name == tool]
    description = listed.input_schema["properties"][param]["description"]
    assert [value for value in values if value not in description] == []


def test_every_row_cap_and_offset_is_bound_to_a_constant(server):
    """A new literal in a schema fails here instead of passing unseen."""
    capped = {
        (tool.name, param)
        for tool in _list_tools(server)
        for param in tool.input_schema["properties"]
        if param in ("limit", "offset")
    }
    assert capped == {(tool, param) for tool, param, _, _ in BOUNDS if param}


def test_the_search_query_has_a_length_bound(server):
    [listed] = [t for t in _list_tools(server) if t.name == "search"]
    assert listed.input_schema["properties"]["query"]["maxLength"] == yahoo.QUERY_MAX


@pytest.mark.parametrize("tool", ["get_sector", "get_industry", "get_market"])
def test_a_browse_key_has_a_length_bound(server, tool):
    [listed] = [t for t in _list_tools(server) if t.name == tool]
    assert listed.input_schema["properties"]["key"]["maxLength"] == yahoo.KEY_MAX


def test_the_period_names_its_longest_count(server):
    [listed] = [t for t in _list_tools(server) if t.name == "get_history"]
    description = listed.input_schema["properties"]["period"]["description"]
    assert f"at most {yahoo.PERIOD_YEARS_MAX} years" in description


def _max_lengths(node) -> list[int]:
    if isinstance(node, dict):
        own = [node["maxLength"]] if "maxLength" in node else []
        return own + [n for value in node.values() for n in _max_lengths(value)]
    if isinstance(node, list):
        return [n for value in node for n in _max_lengths(value)]
    return []


def test_every_text_of_the_screener_has_its_length_bound(server):
    """The field, both forms of a text value and the sort, one constant."""
    [listed] = [t for t in _list_tools(server) if t.name == "screen"]
    assert _max_lengths(listed.input_schema) == [yahoo.SCREEN_TEXT_MAX] * 4


# What a description must say, a phrase each, for the cases a model would
# otherwise read wrong.
SAYS = [
    ("get_quotes", "fails only when"),
    ("get_quote", "GBp, ZAc or ILA is in hundredths of GBP, ZAR or ILS"),
    ("get_quote", "thousandths of KWD"),
    ("get_calendar", "a date before today has passed"),
]


@pytest.mark.parametrize("tool,phrase", SAYS)
def test_a_description_says_what_it_must(server, tool, phrase):
    [listed] = [t for t in _list_tools(server) if t.name == tool]
    assert phrase in (listed.description or "")


def test_the_instructions_name_the_currency_of_the_statements(server):
    """A market cap or a statement figure is not always in the price's currency."""
    assert "`financialCurrency` of `get_company_info`" in server.instructions
    assert "market cap and statement figure is" not in server.instructions


def test_the_instructions_count_statements_and_shares_as_equity_only(server):
    """`get_financials` and `get_shares` answer a fund with that error too."""
    assert "statement and share-count data exist for equities only" in (
        server.instructions
    )


def test_the_server_names_its_website(server):
    """The initialize handshake points a client at the repository."""
    assert server.website_url == "https://github.com/benethos-hub/yahoo-finance-mcp"


def test_a_tool_defaults_each_argument_as_its_yahoo_function_does(server):
    """A tool hands its arguments on, and a library caller of the yahoo
    function gets what a client gets when both leave one out."""
    differ = []
    for tool in _list_tools(server):
        if tool.name == "server_status":
            continue
        parameters = inspect.signature(getattr(yahoo, tool.name)).parameters
        for name, spec in tool.input_schema["properties"].items():
            assert name in parameters, f"{tool.name} has no yahoo argument {name}"
            default = parameters[name].default
            if spec.get("default", inspect.Parameter.empty) != default:
                differ.append((tool.name, name, spec.get("default"), default))
    assert differ == []


# A name in backticks that reads as a tool: every get_ name, and the tools
# named otherwise.
_TOOL_NAME = re.compile(r"`(get_[a-z_]+|search|screen|server_status)`")


def test_every_tool_a_description_names_exists(server):
    """The instructions and the descriptions send the model to sibling tools,
    and a renamed or dropped one would send it nowhere."""
    tools = _list_tools(server)
    texts = [("instructions", server.instructions or "")]
    for tool in tools:
        texts.append((tool.name, tool.description or ""))
        for name, spec in tool.input_schema["properties"].items():
            texts.append((f"{tool.name}.{name}", spec.get("description", "")))
    names = {tool.name for tool in tools}
    unknown = [
        (where, named)
        for where, text in texts
        for named in _TOOL_NAME.findall(text)
        if named not in names
    ]
    assert unknown == []
