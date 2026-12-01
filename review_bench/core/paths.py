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
    """Shipped lessons: part of the project, changed only by the maintainers' intake."""
    return Path(os.environ.get("REVIEW_BENCH_LESSONS", ROOT / "lessons"))


def local_lessons_dir() -> Path:
    """Local lessons: learned from your own runs (git-ignored); `review-bench share` sends them upstream."""
    return Path(os.environ.get("REVIEW_BENCH_LOCAL_LESSONS", runs_dir() / "lessons"))


def community_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_COMMUNITY", ROOT / "community"))


def leaderboard_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_LEADERBOARD", ROOT / "leaderboard"))


def feedback_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_FEEDBACK", ROOT / "feedback"))
