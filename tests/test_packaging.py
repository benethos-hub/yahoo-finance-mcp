"""Guard the PEP 561 marker that makes the annotations reach installers.

Every module here is annotated and mypy runs as a CI gate, but none of that
reaches anyone who installs the package. A type checker treats an installed
package without a ``py.typed`` marker as untyped and skips it entirely, however
complete the annotations are. Removing the file breaks downstream type checking
without breaking a single test, an import or the build, so the loss would be
silent.

This covers the file in the source tree. Whether it survives into the built
wheel is a separate question, checked in the release workflow, because a file
that exists is not the same as a file that ships.
"""

from __future__ import annotations

import os
import re
import tomllib
from collections import Counter
from pathlib import Path

import pytest

import benethos_yahoo_finance_mcp
from repo_helpers import tracked, workflow_job

PACKAGE_DIR = Path(benethos_yahoo_finance_mcp.__file__).resolve().parent
MARKER = PACKAGE_DIR / "py.typed"


def test_py_typed_marker_sits_next_to_the_code() -> None:
    """PEP 561 looks for the marker inside the package directory itself."""
    assert MARKER.is_file(), (
        f"{MARKER} is missing. Without it a type checker skips this package "
        "entirely and every annotation in it goes unused."
    )


def test_py_typed_marker_is_empty() -> None:
    """PEP 561 defines no content for the file, so it stays empty."""
    assert MARKER.read_bytes() == b"", (
        "py.typed is a marker, not a configuration file. Content in it is at "
        "best ignored and at worst misleading."
    )


# The documentation quotes the current version in a handful of places, as an
# example to copy. Three of them were missed during a release and found only by
# sweeping the repository a second time, which is not a method. A reader
# copying a stale example pins the version before the one they are reading
# about, which is worse than no example.
#
# The failure mode here is forgetting, not difficulty, so this asserts rather
# than generates: nothing is rewritten, the suite simply goes red until the
# examples agree with the package.
REPO = PACKAGE_DIR.parent.parent
PYPROJECT = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


# Every check in this file compares against `__version__`, which is read from
# the *installed* metadata, not from pyproject.toml. A bump of pyproject.toml
# without `uv sync` leaves the previous version installed, and the checks
# below then call the README up to date and pyproject's new version nowhere,
# or the other way round. This names the actual cause.
def test_installed_version_is_the_one_in_pyproject():
    declared = PYPROJECT["project"]["version"]
    installed = benethos_yahoo_finance_mcp.__version__
    assert installed == declared, (
        f"pyproject.toml says {declared}, the installed package says {installed}. "
        "Run `uv sync --extra dev` before reading anything else this file reports."
    )


VERSION_EXAMPLES = (
    # An exact pin of the distribution, as the install section shows it.
    ("README.md", r"benethos-yahoo-finance-mcp==(\d+\.\d+\.\d+)"),
    # An exact image tag in backticks. `:0.4` names a minor line on purpose and
    # has only two components, so it is not matched.
    ("README.md", r"`:(\d+\.\d+\.\d+)`"),
    # The version the production compose template starts with.
    ("containers/production/.env.example", r"(?m)^YAHOO_FINANCE_MCP_VERSION=(\S+)$"),
    # The version people are asked to report in a bug.
    (".github/ISSUE_TEMPLATE/bug_report.yml", r'placeholder: "(\d+\.\d+\.\d+)"'),
    # The MCP Registry entry, its own version and the PyPI package's. The
    # image tag in it is caught by the sweep below.
    (".github/publish/mcp-registry/server.json", r'"version": "(\d+\.\d+\.\d+)"'),
    # The Claude Desktop bundle's manifest.
    (".github/publish/mcpb/manifest.json", r'"version": "(\d+\.\d+\.\d+)"'),
)

# The minor-line tag, `:0.5`, which follows patch releases rather than naming
# one. It is right for it to stay put across a patch bump and wrong for it to
# stay put across a minor one, so it is compared against the first two
# components instead of the whole version. Missed by eye on the 0.5.0 bump,
# where the README and the compose file of the day both still said `:0.4`.
MINOR_LINE_EXAMPLES = (("README.md", r"`:(\d+\.\d+)`"),)


# The lists above name the places known today, and a new example anywhere else,
# the concept, a comment, a file that does not exist yet, would not be on them.
# The 0.7.1 bump needed a sweep by hand to rule that out. This sweep reads every
# text file of the repository for the shapes a copyable pin takes, so the next
# example is checked from the day it is written. The changelog is history and
# quotes every old version on purpose.
PIN_SHAPES = (
    re.compile(r"benethos-yahoo-finance-mcp==(\d+\.\d+\.\d+)"),
    re.compile(r"yahoo-finance-mcp:(\d+\.\d+\.\d+)\b"),
    re.compile(r"`:(\d+\.\d+\.\d+)`"),
    re.compile(r"YAHOO_FINANCE_MCP_VERSION=(\d+\.\d+\.\d+)"),
)
_TEXT_SUFFIXES = {".md", ".yml", ".yaml", ".toml", ".py", ".txt", ".example", ".json"}
_SKIP_DIRS = {"build", "dist", "htmlcov", "node_modules", "__pycache__"}
_HISTORY = {"CHANGELOG.md"}


def _repository_text_files() -> list[Path]:
    """Every text file in the checkout, without virtualenvs, caches or builds."""
    files = []
    for root, dirs, names in os.walk(REPO):
        # Pruned in place, so a virtualenv is never walked at all.
        dirs[:] = [
            d
            for d in dirs
            if d not in _SKIP_DIRS
            and not d.endswith(".egg-info")
            and (not d.startswith(".") or d == ".github")
        ]
        for name in names:
            path = Path(root) / name
            if name in _HISTORY:
                continue
            if path.suffix in _TEXT_SUFFIXES or name == "Dockerfile":
                files.append(path)
    return files


def test_no_stale_version_pin_anywhere_in_the_repository():
    current = benethos_yahoo_finance_mcp.__version__
    found: dict[str, set[str]] = {}
    for path in _repository_text_files():
        text = path.read_text(encoding="utf-8")
        for shape in PIN_SHAPES:
            for version in shape.findall(text):
                found.setdefault(version, set()).add(path.relative_to(REPO).as_posix())

    # The README's own pins must be among the hits, or the walk missed files. Any
    # version will do: right after a bump they are all stale, and the list
    # below is what says where.
    assert any("README.md" in paths for paths in found.values()), (
        "the sweep did not see README.md's pins, so it checked nothing"
    )
    stale = {
        version: sorted(paths) for version, paths in found.items() if version != current
    }
    assert not stale, (
        f"pins of an older release outside the changelog: {stale}. The package is "
        f"at {current}, and anyone copying them pins the release before it."
    )


@pytest.mark.parametrize(("relative_path", "pattern"), VERSION_EXAMPLES)
def test_documented_version_examples_are_current(relative_path, pattern):
    text = (REPO / relative_path).read_text(encoding="utf-8")
    found = re.findall(pattern, text)

    # A pattern that stops matching would let this pass while checking nothing.
    assert found, f"{relative_path} no longer contains {pattern!r}"

    stale = sorted({v for v in found if v != benethos_yahoo_finance_mcp.__version__})
    assert not stale, (
        f"{relative_path} still shows {stale}, the package is at "
        f"{benethos_yahoo_finance_mcp.__version__}. Anyone copying that example "
        "pins an older release than the one they are reading about."
    )


@pytest.mark.parametrize(("relative_path", "pattern"), MINOR_LINE_EXAMPLES)
def test_documented_minor_line_examples_are_current(relative_path, pattern):
    text = (REPO / relative_path).read_text(encoding="utf-8")
    found = re.findall(pattern, text)

    assert found, f"{relative_path} no longer contains {pattern!r}"

    major, minor, *_ = benethos_yahoo_finance_mcp.__version__.split(".")
    current = f"{major}.{minor}"
    stale = sorted({v for v in found if v != current})
    assert not stale, (
        f"{relative_path} still offers {stale} as the minor line to follow, but "
        f"the package is on {current}. That tag stops at the previous minor and "
        "never sees this release."
    )


# Step 3 of the release checklist: `[Unreleased]` closed as the new version
# with its date, and the two compare links at the foot moved along. A bump with
# the changelog still open passed every check above, and the release notes are
# taken from exactly that section.
CHANGELOG_SECTION = re.compile(r"^## \[([^\]]+)\](?: - (\d{4}-\d{2}-\d{2}))?$", re.M)
CHANGELOG_LINK = re.compile(r"^\[([^\]]+)\]: (\S+)$", re.M)


def test_changelog_closes_the_current_release():
    current = benethos_yahoo_finance_mcp.__version__
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    sections = CHANGELOG_SECTION.findall(text)
    names = [name for name, _ in sections]

    assert names[:2] == ["Unreleased", current], (
        f"CHANGELOG.md opens with {names[:2]}, expected ['Unreleased', "
        f"'{current}']: close `[Unreleased]` as `## [{current}] - <date>` and "
        "start a new empty one above it."
    )
    assert dict(sections)[current], f"`## [{current}]` in CHANGELOG.md has no date"

    compare = PYPROJECT["project"]["urls"]["Repository"] + "/compare/"
    previous = names[2]
    links = dict(CHANGELOG_LINK.findall(text))
    expected = {
        "Unreleased": f"{compare}v{current}...HEAD",
        current: f"{compare}v{previous}...v{current}",
    }
    wrong = {
        name: links.get(name)
        for name, url in expected.items()
        if links.get(name) != url
    }
    assert not wrong, (
        f"compare links at the foot of CHANGELOG.md are {wrong}, expected "
        f"{ {name: expected[name] for name in wrong} }"
    )


def test_changelog_lists_are_tight():
    """No blank line between two entries of one list.

    One blank line makes Markdown set the whole list loose, every entry a
    paragraph, so that list stands apart from every other on GitHub and in
    the release notes. It slipped into 0.16.0 and 0.17.0 alike.
    """
    lines = (REPO / "CHANGELOG.md").read_text(encoding="utf-8").split("\n")
    loose = [
        number + 1
        for number in range(1, len(lines) - 1)
        if not lines[number]
        and lines[number + 1].startswith("- ")
        and lines[number - 1].startswith(("- ", "  "))
    ]
    assert not loose, (
        f"CHANGELOG.md has a blank line between two entries at lines {loose}"
    )


# The supported Pythons are written down in four places that nothing ties
# together: the classifiers in pyproject.toml, its requires-python, the CI
# matrix, and the matrix entry that measures coverage (plus the oldest Python
# lowest-versions installs). Adding 3.15 meant editing each by hand, and one
# left behind would have kept every check green. The test and lowest-versions
# jobs call the organisation's reusable workflows, whose defaults could move
# on their own, so ci.yml passes the versions explicitly and these tests read
# them there. ci.yml is read with regular expressions, which is enough for
# these few lines and needs no YAML parser.
CI = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _matrix_versions() -> list[str]:
    match = re.search(r"^\s*python-versions: '\[([^\]]*)\]'", CI, re.M)
    assert match, "ci.yml no longer passes python-versions to the test job"
    versions = re.findall(r'"(\d+\.\d+)"', match.group(1))
    assert versions, f"no versions found in {match.group(0).strip()!r}"
    return sorted(versions, key=_version_key)


def _job_input(job_workflow: str, name: str) -> str:
    """The value ci.yml passes as ``name`` to the job calling ``job_workflow``."""
    block = re.search(
        r"uses: benethos-hub/\.github/\.github/workflows/"
        rf"{re.escape(job_workflow)}@\S+\n((?:[ \t]+.*\n)+)",
        CI,
    )
    assert block, f"ci.yml no longer calls {job_workflow}"
    value = re.search(
        rf"^\s+{re.escape(name)}: \"?([^\"\n]+)\"?$", block.group(1), re.M
    )
    assert value, f"ci.yml passes no {name} to {job_workflow}"
    return value.group(1)


def test_classifiers_name_exactly_the_tested_pythons():
    prefix = "Programming Language :: Python :: "
    classified = sorted(
        (
            c.removeprefix(prefix)
            for c in PYPROJECT["project"]["classifiers"]
            if re.fullmatch(re.escape(prefix) + r"\d+\.\d+", c)
        ),
        key=_version_key,
    )
    matrix = _matrix_versions()
    assert classified == matrix, (
        f"pyproject.toml classifies Python {classified}, CI tests {matrix}. "
        "Add or drop the version in both places."
    )


def test_coverage_runs_on_the_newest_tested_python():
    newest = _matrix_versions()[-1]
    coverage = _job_input("python-tests.yml", "coverage-python")
    assert coverage == newest, (
        f"the test job measures coverage on Python {coverage}, the newest tested "
        f"Python is {newest}"
    )
    assert _job_input("python-tests.yml", "cov") == "benethos_yahoo_finance_mcp"


def test_the_coverage_badge_is_written_and_published_from_main_only():
    """The README shows the badge from the badges branch. A pull request must
    not publish it, so it never waits on a check a pull request lacks."""
    assert _job_input("python-tests.yml", "badge") == "true"
    job = workflow_job(CI, "coverage-badge")
    assert "if: github.event_name == 'push'" in job
    assert "needs: test" in job
    assert "contents: write" in job
    assert "workflows/coverage-badge.yml@main" in job


# The range the prose names, "Python 3.11-3.15", in the files a contributor
# reads first, with a hyphen or the README's en dash. The changelog is history
# and keeps the ranges of its day.
_PROSE_RANGE = re.compile(r"Python(?::\*\*)? (\d+\.\d+)[-–](\d+\.\d+)")


@pytest.mark.parametrize(
    "relative_path",
    ["CLAUDE.md", "README.md", "docs/concept/transport-and-runtime.md"],
)
def test_the_documented_python_range_is_the_matrix(relative_path):
    text = (REPO / relative_path).read_text(encoding="utf-8")
    ranges = set(_PROSE_RANGE.findall(text))
    assert ranges, f"{relative_path} no longer names a Python range"
    matrix = _matrix_versions()
    assert ranges == {(matrix[0], matrix[-1])}, (
        f"{relative_path} names Python {sorted(ranges)}, CI tests "
        f"{matrix[0]}-{matrix[-1]}"
    )


def test_the_oldest_tested_python_is_the_floor_everywhere():
    """The floor may name a patch of the oldest tested Python: 3.11.5 is the
    first soupsieve 4 runs on, and below it the lock fell back to a release
    with a known hole and no fix. CI installs the newest patch of 3.11."""
    oldest = _matrix_versions()[0]
    requires = PYPROJECT["project"]["requires-python"]
    assert re.fullmatch(rf">={re.escape(oldest)}(\.\d+)?", requires), (
        f"requires-python is {requires!r}, the oldest tested Python is {oldest}"
    )
    lowest = _job_input("python-lowest-versions.yml", "python-version")
    assert lowest == oldest, (
        f"lowest-versions installs on {lowest}, the oldest tested Python is {oldest}"
    )


def _layout_paths() -> list[str]:
    """Every path the "Project layout" block of CLAUDE.md names, by its indent."""
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    block = text.split("## Project layout", 1)[1].split("```", 2)[1]
    paths, parents = [], []
    for line in block.splitlines():
        entry = line.split("#", 1)[0].rstrip()
        if not entry.strip():
            continue
        depth = (len(entry) - len(entry.lstrip())) // 2
        del parents[depth:]
        paths.append("".join(parents) + entry.strip())
        parents.append(entry.strip())
    return paths


def test_every_path_in_the_layout_block_exists() -> None:
    paths = _layout_paths()
    assert "src/benethos_yahoo_finance_mcp/logbook/_describe.py" in paths
    missing = [p for p in paths if not (REPO / p).exists()]
    assert not missing, f"CLAUDE.md names paths that do not exist: {missing}"


def test_everything_outside_the_package_is_in_the_layout_block() -> None:
    """A new folder at the root or a script outside src/ came through unnamed,
    and scripts/ went into the block by hand. Most scripts stand only in a
    comment of the block, so a file name counts anywhere in its text."""
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    block = text.split("## Project layout", 1)[1].split("```", 2)[1]
    paths = _layout_paths()
    files = [path.relative_to(REPO).as_posix() for path in tracked()]
    folders = {name.split("/", 1)[0] for name in files if "/" in name}
    unnamed = sorted(
        folder
        for folder in folders
        if not any(path.startswith(folder + "/") for path in paths)
    )
    unnamed += [
        name
        for name in files
        if name.endswith(".py")
        and not name.startswith("src/")
        and Path(name).name != "conftest.py"
        and not Path(name).name.startswith("test_")
        and Path(name).name not in block
    ]
    assert not unnamed, f"the layout block of CLAUDE.md does not name: {unnamed}"


def _unnamed(package: Path, docs: str, layout: set[str]) -> list[str]:
    """The modules of ``package`` that ``docs`` and ``layout`` do not name.

    A module is named by its path in the package (``logbook/cache.py``),
    in the text or in the layout block. Its bare file name is enough only
    while no other module of the package has it, so a second ``cache.py``
    is not named by the first one's mention. A package's ``__init__.py``
    is named with its folder. The eight subject modules of tools/ and
    yahoo/ are named once, as subjects.
    """
    [subjects] = re.findall(r"one per\s+subject \(([^)]+)\)", docs)
    subject_files = {s.strip() + ".py" for s in subjects.split(",")}
    modules = sorted(package.rglob("*.py"))
    names = Counter(path.name for path in modules)

    def named(path: Path) -> bool:
        relative = path.relative_to(package).as_posix()
        folder = relative.removesuffix(path.name)
        if relative in layout or re.search(rf"(?<![\w/]){re.escape(relative)}", docs):
            return True
        if path.name == "__init__.py":
            return folder == "" or folder in layout
        if folder in ("tools/", "yahoo/") and path.name in subject_files:
            return True
        return names[path.name] == 1 and path.name in docs

    return [path.relative_to(package).as_posix() for path in modules if not named(path)]


def test_every_module_is_named_in_claude_md_or_the_concept() -> None:
    """A module nobody names is one a contributor will not find the rules of."""
    files = [REPO / "CLAUDE.md", *sorted((REPO / "docs").rglob("*.md"))]
    docs = "".join(path.read_text(encoding="utf-8") for path in files)
    prefix = PACKAGE_DIR.relative_to(REPO).as_posix() + "/"
    layout = {p.removeprefix(prefix) for p in _layout_paths() if p.startswith(prefix)}
    unnamed = _unnamed(PACKAGE_DIR, docs, layout)
    assert not unnamed, f"named in neither CLAUDE.md nor docs/: {unnamed}"


def test_a_second_module_of_a_name_needs_its_folder(tmp_path: Path) -> None:
    """The bare name of the first ``cache.py`` used to name both."""
    for module in ("cache.py", "logbook/cache.py", "logbook/__init__.py"):
        (tmp_path / module).parent.mkdir(exist_ok=True)
        (tmp_path / module).write_text("", encoding="utf-8")
    docs = "one per subject (quotes) ... `cache.py` holds the result cache."
    assert _unnamed(tmp_path, docs, {"logbook/"}) == ["logbook/cache.py"]
    assert _unnamed(tmp_path, docs + " and `logbook/cache.py` its lines", set()) == [
        "logbook/__init__.py"
    ]


def test_the_build_backend_is_pinned_exactly() -> None:
    """uv.lock pins what runs, not what builds this package.

    An image build and the first start of the pinned bundle build the wheel,
    so a range here would take whatever hatchling is newest on that day.
    """
    [backend] = PYPROJECT["build-system"]["requires"]
    assert re.fullmatch(r"hatchling==\d+\.\d+\.\d+", backend), backend


def test_the_main_dependencies_stay_inside_a_patch_window() -> None:
    """The auto-update extension and uvx install the newest versions allowed.

    A patch may reach them untested. A minor waits until it was checked: both
    real breaks of this server through a dependency came with one, mcp 2.1.0 and
    pandas 3.1.0.
    """
    requirements = PYPROJECT["project"]["dependencies"]
    for name in ("mcp", "yfinance", "pandas", "pydantic", "lxml", "curl_cffi"):
        pattern = rf"{name}~=\d+\.\d+\.\d+"
        assert [r for r in requirements if re.fullmatch(pattern, r)], name


def _dependabot_uv() -> str:
    """The uv entry of dependabot.yml, as far as the next ecosystem."""
    text = (REPO / ".github/dependabot.yml").read_text(encoding="utf-8")
    return text.split('package-ecosystem: "uv"', 1)[1].split("package-ecosystem", 1)[0]


def test_dependabot_keeps_the_patch_windows() -> None:
    """Left to itself it takes this project for a library and widens the range.

    Its description matches PyPI, which is how Dependabot tells, and a range over
    two minors is no patch window any more.
    """
    assert "versioning-strategy: increase-if-necessary" in _dependabot_uv()


def test_dependabot_proposes_each_of_the_six_alone() -> None:
    """Each of their minors needs its own check, so none comes in a group."""
    excluded = re.search(r"exclude-patterns: \[(.*)\]", _dependabot_uv())
    assert excluded
    for name in (
        '"mcp"',
        '"yfinance"',
        '"pandas"',
        '"pydantic"',
        '"lxml"',
        '"curl*cffi"',
    ):
        assert name in excluded[1], name
