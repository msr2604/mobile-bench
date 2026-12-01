"""Where things live. The bench folder holds data shipped with the bench; the cache holds clones and checkouts."""

from __future__ import annotations

import os
from pathlib import Path

BENCH = Path(__file__).resolve().parents[2]
TASKS_DIR = BENCH / "tasks"
DEMO_DIR = BENCH / "demo"
TOOLCHAINS = BENCH / "environments" / "toolchains.toml"


def runs_dir() -> Path:
    return Path(os.environ.get("IMPL_BENCH_RUNS") or BENCH / "runs")


def cache_dir() -> Path:
    """Clones and scratch checkouts. Large; kept out of the repository."""
    return Path(os.environ.get("IMPL_BENCH_CACHE") or Path.home() / ".cache" / "impl-bench")
