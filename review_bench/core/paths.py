"""Where data lives. Every location can be moved with an environment variable."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def packs_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_PACKS", ROOT / "packs"))


def runs_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_RUNS", ROOT / "runs"))


def lessons_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_LESSONS", ROOT / "lessons"))


def feedback_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_FEEDBACK", ROOT / "feedback"))
