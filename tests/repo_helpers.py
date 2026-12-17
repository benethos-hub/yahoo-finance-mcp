"""Reading the repository's own files the way several tests need them.

A job cut out of a workflow, and a script that is no module of the package
loaded as one.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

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
