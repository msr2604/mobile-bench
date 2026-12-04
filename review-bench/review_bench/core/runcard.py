"""Run cards: one JSON file per run, the contract between the runner and everything that learns from runs.

A card holds scores and counts only, never reviewer text or task content, so it is
safe to share (for example as a leaderboard submission).
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from review_bench.core import __version__
from review_bench.core.paths import runs_dir

SCHEMA = "review-bench/run-card@1"


def _rate(num: float, den: float) -> float | None:
    """None when there is nothing to measure (no clean tasks, no high-severity defects), never a fake 0."""
    return round(num / den, 4) if den else None


def review_score(recall: float | None, clean_pass: float | None) -> float | None:
    """Harmonic mean of bugs found and correct approvals: high only when a reviewer does both."""
    if recall is None or clean_pass is None:
        return None
    return round(2 * recall * clean_pass / (recall + clean_pass), 4) if recall + clean_pass else 0.0


def _group(results: list[dict], key) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        for k in key(r):
            groups[k].append(r)
    out = {}
    for k, rs in sorted(groups.items()):
        total = sum(len(r["expected_buckets"]) for r in rs)
        found = sum(len(r["found"]) for r in rs)
        out[k] = {
            "tasks": len({r["task_id"] for r in rs}),
            "attempts": len(rs),
            "defects": total,
            "recall": _rate(found, total),
            "false_positives_per_task": _rate(sum(r["false_positives"] for r in rs), len(rs)),
        }
    return out


def per_bucket(results: list[dict]) -> dict:
    """Recall per bucket counts each expected defect in its own bucket."""
    found: dict[str, int] = defaultdict(int)
    total: dict[str, int] = defaultdict(int)
    for r in results:
        for i, b in enumerate(r["expected_buckets"]):
            total[b] += 1
            found[b] += 1 if i in r["found"] else 0
    return {b: {"defects": total[b], "recall": _rate(found[b], total[b])} for b in sorted(total)}


def repeat_stats(results: list[dict]) -> dict:
    """How stable a reviewer is when it sees the same task again.

    recall_by_repeat: pooled recall of each repeat (1st attempt of every task, 2nd, ...).
    unstable_tasks: tasks where some attempts found a defect that other attempts missed.
    """
    by_repeat: dict[int, list[dict]] = defaultdict(list)
    by_task: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_repeat[r.get("repeat", 1)].append(r)
        by_task[r["task_id"]].append(r)
    recall_by_repeat = []
    for _, rs in sorted(by_repeat.items()):
        total = sum(len(r["expected_buckets"]) for r in rs)
        recall_by_repeat.append(_rate(sum(len(r["found"]) for r in rs), total))
    unstable = sorted(t for t, rs in by_task.items() if len({tuple(sorted(r["found"])) for r in rs}) > 1)
    task_found_rate = {
        t: _rate(sum(len(r["found"]) for r in rs), sum(len(r["expected_buckets"]) for r in rs))
        for t, rs in sorted(by_task.items()) if rs[0]["expected_buckets"]  # clean tasks have nothing to find
    }
    return {"recall_by_repeat": recall_by_repeat, "unstable_tasks": unstable, "task_found_rate": task_found_rate}


def median_review_s(results: list[dict]) -> float | None:
    """Typical seconds one review took (Inspect's working time, so queueing for a free slot is left out)."""
    times = sorted(r["review_s"] for r in results if isinstance(r.get("review_s"), (int, float)))
    if not times:
        return None
    mid = len(times) // 2
    return round(times[mid] if len(times) % 2 else (times[mid - 1] + times[mid]) / 2, 1)


def build_card(meta: dict, results: list[dict]) -> dict:
    """meta: model, variant, selection, started, duration_s, tokens (optional).

    results: one dict per task with task_id, pack, split, expected_buckets,
    expected_severities, plus the fields from core.scoring.score().
    """
    defects = sum(len(r["expected_buckets"]) for r in results)
    high_total = sum(r["high_total"] for r in results)
    now = datetime.now(UTC)
    model_slug = str(meta.get("model", "unknown")).replace("/", "_")
    return {
        "schema": SCHEMA,
        "run_id": f"{now:%Y%m%dT%H%M%SZ}-{model_slug}-{meta.get('variant', 'base')}"
                  + ("" if ((meta.get("selection") or {}).get("context") or "diff") == "diff" else f"-{meta['selection']['context']}"),
        "created": now.isoformat(timespec="seconds"),
        "bench_version": __version__,
        "model": meta.get("model"),
        "variant": meta.get("variant", "base"),
        "eval_id": meta.get("eval_id"),
        "selection": meta.get("selection", {}),
        "repeats": meta.get("repeats", 1),
        "duration_s": meta.get("duration_s"),
        "tokens": meta.get("tokens"),
        "totals": {
            "tasks": len({r["task_id"] for r in results}),
            "attempts": len(results),
            "defects": defects,
            "recall": _rate(sum(len(r["found"]) for r in results), defects),
            "high_severity_recall": _rate(sum(r["high_found"] for r in results), high_total),
            "bucket_agreement": _rate(sum(len(r.get("bucket_agreed") or []) for r in results), sum(len(r["found"]) for r in results)),
            "false_positives_per_task": _rate(sum(r["false_positives"] for r in results), len(results)),
            "also_valid_per_task": _rate(sum(r.get("also_valid_found") or 0 for r in results), len(results)),
            "parse_failures": sum(1 for r in results if not r["parsed_ok"]),
            "clean_tasks": len({r["task_id"] for r in results if not r["expected_buckets"]}),
            "clean_pass_rate": (clean := _rate(sum(1 for r in results if r.get("clean_pass")),
                                               sum(1 for r in results if not r["expected_buckets"]))),
            "review_score": review_score(_rate(sum(len(r["found"]) for r in results), defects), clean),
            "median_review_s": median_review_s(results),
            "noise_per_clean_task": _rate(sum(r["false_positives"] for r in results if not r["expected_buckets"]),
                                          sum(1 for r in results if not r["expected_buckets"])),
        },
        "per_pack": _group(results, lambda r: [r["pack"]]),
        "per_split": _group(results, lambda r: [r["split"]]),
        "per_bucket": per_bucket(results),
        "stability": repeat_stats(results),
        "results": results,
    }


def write_card(card: dict, directory: Path | None = None) -> Path:
    directory = directory or runs_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{card['run_id']}.json"
    path.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    return path


def load_cards(directory: Path | None = None) -> list[dict]:
    """All run cards, oldest first. When one eval has several cards (rescored), the newest wins."""
    directory = directory or runs_dir()
    by_eval: dict[str, dict] = {}
    cards = []
    for path in sorted(directory.glob("*.json")):
        try:
            card = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if card.get("schema") != SCHEMA:
            continue
        if card.get("eval_id"):
            if card["eval_id"] not in by_eval or card["created"] >= by_eval[card["eval_id"]]["created"]:
                by_eval[card["eval_id"]] = card
        else:
            cards.append(card)
    return sorted(cards + list(by_eval.values()), key=lambda c: c["created"])


def intervals(results: list[dict], draws: int = 2000, seed: int = 0, level: float = 0.95) -> dict:
    """95% bootstrap ranges for the headline rates, resampling whole tasks (all attempts of a task stay together).

    Tasks, not attempts, are the unit: three attempts at one task are not three independent samples.
    Returns {metric: (low, high)}; a metric with nothing to measure is left out.
    """
    import random

    by_task: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_task[r["task_id"]].append(r)
    bug_ids = sorted(t for t, rs in by_task.items() if rs[0]["expected_buckets"])
    clean_ids = sorted(t for t, rs in by_task.items() if not rs[0]["expected_buckets"])
    rng = random.Random(seed)
    samples: dict[str, list[float]] = defaultdict(list)
    for _ in range(draws):
        # resample bug and clean tasks separately so every draw keeps the real mix
        picked = [by_task[t] for t in rng.choices(bug_ids, k=len(bug_ids))] if bug_ids else []
        cleans = [by_task[t] for t in rng.choices(clean_ids, k=len(clean_ids))] if clean_ids else []
        found = sum(len(r["found"]) for rs in picked for r in rs)
        total = sum(len(r["expected_buckets"]) for rs in picked for r in rs)
        recall = found / total if total else None
        n_clean = sum(len(rs) for rs in cleans)
        clean = sum(1 for rs in cleans for r in rs if r.get("clean_pass")) / n_clean if n_clean else None
        for name, value in (("recall", recall), ("clean_pass_rate", clean), ("review_score", review_score(recall, clean))):
            if value is not None:
                samples[name].append(value)
    out = {}
    for name, values in samples.items():
        values.sort()
        lo = values[int((1 - level) / 2 * len(values))]
        hi = values[min(len(values) - 1, int((1 + level) / 2 * len(values)))]
        out[name] = (round(lo, 4), round(hi, 4))
    return out
