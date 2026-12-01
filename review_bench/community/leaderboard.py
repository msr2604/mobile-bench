"""Build the public leaderboard from shared run summaries (leaderboard/submissions/*.json)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from review_bench.core.paths import leaderboard_dir


def _minor(version: str) -> str:
    return ".".join(str(version).split(".")[:2])


def build() -> tuple[Path, Path]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for path in sorted((leaderboard_dir() / "submissions").glob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        sel = s.get("selection") or {}
        if sel.get("packs") or sel.get("platform") or sel.get("buckets") or sel.get("ids") or sel.get("exclude_licenses") or s.get("variant") != "base":
            continue  # the leaderboard compares full, base runs only (no quickstart or filtered runs)
        if (sel.get("split") or "") != "test":
            continue  # dev is for development and lesson trials; heldout stays private
        groups[(s["model"], _minor(s["bench_version"]), sel.get("split") or "all", sel.get("context") or "diff")].append(s)

    def mean(runs: list[dict], key: str) -> float | None:
        vals = [r["totals"].get(key) for r in runs if r["totals"].get(key) is not None]
        return round(sum(vals) / len(vals), 4) if vals else None

    rows = []
    for (model, version, split, context), runs in groups.items():
        rows.append({"model": model, "bench": version, "split": split, "context": context, "runs": len(runs),
                     "contributors": len({r.get("submitted_by") for r in runs}),
                     "recall": mean(runs, "recall"), "high_severity_recall": mean(runs, "high_severity_recall"),
                     "clean_pass_rate": mean(runs, "clean_pass_rate") if any(r["totals"].get("clean_tasks") for r in runs) else None,
                     "false_positives_per_task": mean(runs, "false_positives_per_task"),
                     "bucket_agreement": mean(runs, "bucket_agreement")})
    rows.sort(key=lambda r: (r["bench"], r["split"], r["context"], -(r["recall"] or 0)))
    leaderboard_dir().mkdir(parents=True, exist_ok=True)
    data_path = leaderboard_dir() / "leaderboard.json"
    data_path.write_text(json.dumps({"rows": rows}, indent=2) + "\n", encoding="utf-8")

    pct = lambda x: "-" if x is None else f"{x:.0%}"  # noqa: E731
    lines = ["# Leaderboard", "",
             "Full runs of the test split only (all packs, no task filters), base variant. Built from shared run summaries;",
             "see CONTRIBUTING.md to add yours.", ""]
    for key in sorted({(r["bench"], r["split"], r["context"]) for r in rows}, reverse=True):
        lines += [f"## Bench {key[0]} · {key[1]} split · {key[2]} mode", "",
                  "| Model | Bugs found | Serious bugs | Stays quiet on clean PRs | False alarms/task | Runs | Contributors |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in (r for r in rows if (r["bench"], r["split"], r["context"]) == key):
            lines.append(f"| {r['model']} | {pct(r['recall'])} | {pct(r['high_severity_recall'])} | {pct(r['clean_pass_rate'])} | "
                         f"{r['false_positives_per_task']:.2f} | {r['runs']} | {r['contributors']} |")
        lines.append("")
    if not rows:
        lines.append("No submissions yet.")
    md_path = leaderboard_dir() / "LEADERBOARD.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data_path, md_path
