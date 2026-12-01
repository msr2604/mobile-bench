"""Run cards: one JSON file per run with the settings, every attempt and the totals."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from impl_bench.core import paths


def totals(attempts: list[dict]) -> dict:
    """Resolve rate over attempts, overall and per framework and per platform."""
    def rate(rows):
        return sum(r["resolved"] for r in rows) / len(rows) if rows else None

    by_fw, by_platform, by_task = defaultdict(list), defaultdict(list), defaultdict(list)
    for a in attempts:
        by_fw[a["framework"]].append(a)
        by_task[a["task"]].append(a)
        for p, v in a["platforms"].items():
            by_platform[p].append(v)
    return {
        "attempts": len(attempts),
        "tasks": len(by_task),
        "resolve_rate": rate(attempts),
        "solved_at_least_once": sum(any(a["resolved"] for a in rows) for rows in by_task.values()),
        "by_framework": {fw: rate(rows) for fw, rows in sorted(by_fw.items())},
        "by_platform": {p: rate(rows) for p, rows in sorted(by_platform.items())},
        "build_failures": sum(v["status"] == "build_failed" for a in attempts for v in a["platforms"].values()),
        "empty_patches": sum(not a.get("patch_bytes") for a in attempts),
        "errors": sum(bool(a.get("error")) for a in attempts),
        "agent_timeouts": sum(bool(a.get("agent", {}).get("timed_out")) for a in attempts),
    }


def save(card: dict) -> Path:
    path = paths.runs_dir() / card["run_id"] / "card.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    return path


def load_all() -> list[dict]:
    cards = []
    for path in sorted(paths.runs_dir().glob("*/card.json")):
        try:
            cards.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return cards
