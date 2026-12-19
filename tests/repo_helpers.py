"""Reading the repository's own files the way several tests need them.

A job cut out of a workflow, a script that is no module of the package
loaded as one, and the links and headings of a Markdown file.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
from functools import cache
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Where the next job starts: its key, or the comment above it, both indented by
# two like every job. The lines of a job are indented by four or more.
_NEXT_JOB = re.compile(r"^  (?:[A-Za-z0-9_-]+:[ \t]*|#.*)$", re.M)


def workflow_job(workflow: str, name: str) -> str:
    """The block of job ``name`` in the text of ``workflow``, up to the next job.

    A blank line inside the job does not end it.
    """
    body = workflow.split(f"\n  {name}:\n", 1)[1]
    return _NEXT_JOB.split(body, maxsplit=1)[0].rstrip()


def load_script(path: Path, name: str) -> ModuleType:
    """The script at ``path``, run as a module called ``name``."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@cache
def tracked() -> tuple[Path, ...]:
    """The files git tracks, as text. A binary file is left out."""
    git = shutil.which("git")
    if git is None:
        pytest.fail("the repository content is read through git, which is missing")
    done = subprocess.run(
        [git, "ls-files", "-z"], cwd=ROOT, capture_output=True, check=False
    )
    if done.returncode != 0:
        pytest.fail("the repository content is read through git: not a git checkout")
    found = []
    for name in filter(None, done.stdout.decode().split("\0")):
        path = ROOT / name
        if path.is_file() and b"\0" not in path.read_bytes():
            found.append(path)
    return tuple(found)


# Only the ``](target)`` tail of a link is matched, never the label before
# it. A badge is a link around an image, ``[![alt](img)](target)``, and a
# pattern that balances the brackets misses the outer target of exactly that.
LINK = re.compile(r"\]\(([^)\s]+)\)")
# An HTML image, like the icon in the README's title, carries it in ``src``.
SRC = re.compile(r"""<img\b[^>]*?\bsrc=["']([^"']+)["']""")
# Fenced code blocks hold example commands and URLs, not links.
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
HEADING = re.compile(r"^(#{1,6}) (.+)$", re.M)


def targets(markdown: str) -> list[str]:
    """Every link target and image source outside code blocks, in order."""
    text = FENCE.sub("", markdown)
    return LINK.findall(text) + SRC.findall(text)


def anchor(heading: str) -> str:
    """GitHub's anchor of a heading: the text without HTML and code marks,
    in lower case, punctuation dropped, spaces as hyphens."""
    text = re.sub(r"<[^>]+>", "", heading).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(markdown: str) -> set[str]:
    """The anchors of the headings outside code blocks. A repeated one gets
    -1, -2 and so on, as on GitHub."""
    found: set[str] = set()
    for _, heading in HEADING.findall(FENCE.sub("", markdown)):
        base = unique = anchor(heading)
        suffix = 0
        while unique in found:
            suffix += 1
            unique = f"{base}-{suffix}"
        found.add(unique)
    return found
