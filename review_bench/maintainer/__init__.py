"""Maintainer: adoption tracking for the project owner. Standard library only; imports no other review_bench module.

Data lives outside the repo, in MAINTAINER_HOME (default ~/.review-bench-maintainer):

    config.json        what to track (repo, PyPI name, Hugging Face dataset, paper ids)
    snapshots/*.json   one file per day; GitHub traffic is kept only 14 days, so collect daily
    adopters.md        hand-kept log: who uses it, where it was cited, talked about or covered
    impact-report.md   generated overview
"""

import os
from pathlib import Path


def home() -> Path:
    return Path(os.environ.get("MAINTAINER_HOME", Path.home() / ".review-bench-maintainer"))
