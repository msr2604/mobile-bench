"""Build the public leaderboard from shared run summaries (leaderboard/submissions/*.json)."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from review_bench.core import runcard
from review_bench.core.paths import leaderboard_dir
from review_bench.core.tasks import load_tasks


MIN_REPEATS = 3  # attempts per task: fewer is a noisier score, and `figures` asks for the same


def _minor(version: str) -> str:
    return ".".join(str(version).split(".")[:2])


def expected_tasks() -> int:
    """Tasks in a full diff-mode run of the current test split; a run that reports another count is partial."""
    return len(load_tasks(split="test", context="diff"))


def _cell(name: str) -> str:
    """A model name from a stranger's bundle, safe inside a markdown table (no links, pipes or line breaks)."""
    return re.sub(r"[^\w./:@+ -]", "", str(name).replace("|", "/"))[:80]


def eligible(s: dict, bench: str, n_tasks: int) -> bool:
    sel = s.get("selection") or {}
    repeats = s.get("repeats")  # from a stranger's bundle: may be missing or not a number
    return (isinstance(repeats, int) and repeats >= MIN_REPEATS
            and s.get("variant") == "base" and not s.get("rescored") and not s.get("partial")
            and (sel.get("split") or "") == "test" and (sel.get("context") or "diff") == "diff"
            and not any(sel.get(k) for k in ("packs", "platform", "buckets", "ids", "exclude_licenses"))
            and _minor(s.get("bench_version", "")) == bench and s.get("totals", {}).get("tasks") == n_tasks)


def build() -> tuple[Path, Path]:
    """One vote per (person, model): their latest eligible run. A model's row is the median over people."""
    from review_bench.core import __version__

    bench, n_tasks = _minor(__version__), expected_tasks()
    latest: dict[tuple[str, str], dict] = {}
    for path in sorted((leaderboard_dir() / "submissions").glob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        if eligible(s, bench, n_tasks):
            key = (s.get("submitted_by", "?"), s["model"])
            if key not in latest or s.get("created", "") > latest[key].get("created", ""):
                latest[key] = s
    data_path, md_path = leaderboard_dir() / "leaderboard.json", leaderboard_dir() / "LEADERBOARD.md"
    if not latest and data_path.exists() and md_path.exists() and json.loads(data_path.read_text(encoding="utf-8")).get("rows"):
        # Right after a new bench version nobody has shared a run of it yet. Keep the last board (its header
        # names its version) instead of replacing it with an empty one.
        return data_path, md_path
    by_model: dict[str, list[dict]] = defaultdict(list)
    for (_, model), s in latest.items():
        by_model[model].append(s)

    def median(runs: list[dict], key: str) -> float | None:
        vals = sorted(r["totals"][key] for r in runs if isinstance(r["totals"].get(key), (int, float)))
        if not vals:
            return None
        mid = len(vals) // 2
        return round(vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2, 4)

    rows = []
    for model, runs in by_model.items():
        row = {"model": model, "bench": bench, "contributors": len(runs)}
        for key in ("recall", "high_severity_recall", "clean_pass_rate", "false_positives_per_task", "bucket_agreement", "median_review_s"):
            row[key] = median(runs, key)
        row["review_score"] = runcard.review_score(row["recall"], row["clean_pass_rate"])
        rows.append(row)
    rows.sort(key=lambda r: -(r["review_score"] or 0))
    leaderboard_dir().mkdir(parents=True, exist_ok=True)
    data_path.write_text(json.dumps({"bench": bench, "test_tasks": n_tasks, "rows": rows}, indent=2) + "\n", encoding="utf-8")

    def pct(x):
        return "-" if x is None else f"{x:.0%}"

    def seconds(x):
        return "-" if x is None else f"{x:.0f} s"

    lines = ["# Leaderboard", "",
             f"Bench {bench}, test split, diff mode: full runs of all {n_tasks} tasks, at least {MIN_REPEATS} attempts each. Each",
             "contributor's latest run counts once per model, and each figure is the median across contributors. Ranked by review",
             "score, the harmonic mean of bugs found and correct approvals, so a reviewer cannot rank well by flagging everything.",
             "Time per review is the median seconds one review took through the contributor's route (CLI, plan or API), so it",
             "reflects the route as well as the model.",
             "Figures are reported by the people who ran them and are not re-run or verified by the project. To add a run,",
             "see [CONTRIBUTING.md](../CONTRIBUTING.md).", "",
             "| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Time per review | Contributors |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        fp = "-" if r["false_positives_per_task"] is None else f"{r['false_positives_per_task']:.2f}"
        lines.append(f"| {_cell(r['model'])} | {pct(r['review_score'])} | {pct(r['recall'])} | {pct(r['high_severity_recall'])} | "
                     f"{pct(r['clean_pass_rate'])} | {fp} | {seconds(r.get('median_review_s'))} | {r['contributors']} |")
    if not rows:
        lines.append("| No eligible runs yet | | | | | | | |")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data_path, md_path
