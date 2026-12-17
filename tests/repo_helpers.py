"""Reading the repository's own files the way several tests need them.

A job cut out of a workflow, and a script that is no module of the package
loaded as one.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def workflow_job(workflow: str, name: str) -> str:
    """The block of job ``name`` in the text of ``workflow``, up to the first
    blank line inside it, so a job with one is cut there."""
    return workflow.split(f"\n  {name}:\n", 1)[1].split("\n\n  ", 1)[0].rstrip()


def load_script(path: Path, name: str) -> ModuleType:
    """The script at ``path``, run as a module called ``name``."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
