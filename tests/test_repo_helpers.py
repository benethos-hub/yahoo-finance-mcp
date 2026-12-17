"""The readers of the repository's own files, held to what their callers assume."""

from __future__ import annotations

from repo_helpers import workflow_job

WORKFLOW = """\
jobs:
  first:
    runs-on: ubuntu-latest
    steps:
      - run: echo one

      - run: echo two

  # The comment above the second job belongs to it.
  second:
    steps:
      - run: echo three
"""


def test_a_job_with_a_blank_line_is_cut_whole():
    """A check of the form "is not in the job" would pass wrongly on a cut job."""
    job = workflow_job(WORKFLOW, "first")
    assert job.endswith("- run: echo two")
    assert "comment" not in job and "three" not in job


def test_the_last_job_runs_to_the_end():
    assert workflow_job(WORKFLOW, "second").strip() == "steps:\n      - run: echo three"
