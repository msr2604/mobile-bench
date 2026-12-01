"""Collect the evidence the planner reasons over. Deterministic, no model calls."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from review_bench.core import lessonfile, runcard
from review_bench.core.packs import load_packs
from review_bench.core.paths import feedback_dir
from review_bench.core.tasks import load_tasks
from review_bench.core.taxonomy import BUCKETS

TARGET_PER_PACK = 50
TARGET_PER_CELL = 6  # tasks per pack x bucket


def coverage() -> dict:
    tasks = load_tasks()
    packs = list(load_packs())
    per_pack = Counter(t["_pack"] for t in tasks)
    cells = Counter((t["_pack"], d["category"]) for t in tasks for d in t["expected"]["defects"])
    status = Counter(t["labels"].get("status", "draft") for t in tasks)
    origin = Counter(t["origin"] for t in tasks)
    gaps = [f"{p} x {b}" for p in packs for b in BUCKETS if cells[(p, b)] < TARGET_PER_CELL]
    return {
        "tasks": len(tasks),
        "per_pack": {p: per_pack.get(p, 0) for p in packs},
        "target_per_pack": TARGET_PER_PACK,
        "label_status": dict(status),
        "origin": dict(origin),
        "empty_cells": sum(1 for p in packs for b in BUCKETS if cells[(p, b)] == 0),
        "thin_cells": len(gaps),
        "total_cells": len(packs) * len(BUCKETS),
    }


def usage(cards: list[dict]) -> dict:
    packs, models, variants, splits = Counter(), Counter(), Counter(), Counter()
    for c in cards:
        models[c.get("model")] += 1
        variants[c.get("variant")] += 1
        for p in c.get("per_pack", {}):
            packs[p] += 1
        for s in c.get("per_split", {}):
            splits[s] += 1
    return {
        "runs": len(cards),
        "first": cards[0]["created"] if cards else None,
        "last": cards[-1]["created"] if cards else None,
        "runs_per_pack": dict(packs),
        "runs_per_model": dict(models),
        "variants": dict(variants),
        "splits": dict(splits),
    }


def quality(cards: list[dict]) -> dict:
    """Latest score per model, and bucket recall pooled over the latest run of each model."""
    latest: dict[str, dict] = {}
    for c in cards:
        latest[c.get("model")] = c
    bucket_found, bucket_total = Counter(), Counter()
    for c in latest.values():
        for b, v in c.get("per_bucket", {}).items():
            bucket_total[b] += v["defects"]
            bucket_found[b] += v["recall"] * v["defects"]
    parse = sum(c["totals"]["parse_failures"] for c in latest.values())
    attempts = sum(c["totals"].get("attempts", c["totals"]["tasks"]) for c in latest.values())
    return {
        "latest_per_model": {m: c["totals"] for m, c in latest.items()},
        "bucket_recall": {b: round(bucket_found[b] / bucket_total[b], 3) for b in bucket_total if bucket_total[b]},
        "parse_failure_rate": round(parse / attempts, 3) if attempts else None,
    }


def lessons_summary() -> dict:
    lessons = lessonfile.load_merged()
    top = sorted((lsn for lsn in lessons if lsn.status != "rejected"), key=lambda lsn: -lsn.seen)[:10]
    return {
        "counts": dict(Counter(lsn.status for lsn in lessons)),
        "top": [{"title": lsn.title, "scope": lsn.scope, "status": lsn.status, "seen": lsn.seen} for lsn in top],
    }


def feedback() -> list[str]:
    """Free-text notes in feedback/*.md (exported issues, user emails, talk questions)."""
    folder = feedback_dir()
    notes = []
    for path in sorted(folder.glob("*.md")) if folder.exists() else []:
        text = path.read_text(encoding="utf-8").strip()
        if text:
            notes.append(f"[{path.stem}] {text[:1500]}")
    return notes


def adoption(snapshot_dir: Path | None) -> dict | None:
    """Latest maintainer snapshot, if the maintainer passes its folder. Read as a plain JSON file."""
    if not snapshot_dir or not snapshot_dir.exists():
        return None
    files = sorted(snapshot_dir.glob("*.json"))
    if not files:
        return None
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    return {"date": files[-1].stem, "summary": data.get("summary", {})}


def gather(snapshot_dir: Path | None = None) -> dict:
    cards = runcard.load_cards()
    return {
        "coverage": coverage(),
        "usage": usage(cards),
        "quality": quality(cards),
        "lessons": lessons_summary(),
        "feedback": feedback(),
        "adoption": adoption(snapshot_dir),
    }
