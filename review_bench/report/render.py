"""Render a run card as Markdown: headline numbers, where the reviewer is strong or weak, what it missed,
how noisy it is, and what to do next. Optionally compares with the shared leaderboard."""

from __future__ import annotations

import json
from pathlib import Path

from review_bench.core.paths import leaderboard_dir
from review_bench.core.tasks import load_tasks
from review_bench.core.taxonomy import BUCKETS, tags_for


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{x:.0%}"


def leaderboard_rows(path: Path | None = None) -> list[dict]:
    path = path or leaderboard_dir() / "leaderboard.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("rows", [])


def render(card: dict, leaderboard: list[dict] | None = None) -> str:
    t = card["totals"]
    sel = card.get("selection") or {}
    tasks = {x["id"]: x for x in load_tasks()}
    lines = [
        f"# Review report: {card['model']}",
        "",
        f"{card['created'][:10]} · bench {card['bench_version']} · split {sel.get('split') or 'all'} · "
        f"{sel.get('context') or 'diff'} mode · {t['tasks']} tasks x {card.get('repeats', 1)} repeats",
        "",
        "## Headline",
        "",
        "| Bugs found | Serious bugs found | Stays quiet on clean PRs | False alarms per task | Bucket agreement |",
        "| --- | --- | --- | --- | --- |",
        f"| {_pct(t['recall'])} | {_pct(t['high_severity_recall'])} | "
        f"{_pct(t['clean_pass_rate']) if t.get('clean_tasks') else '-'} | {t['false_positives_per_task']:.2f} | "
        f"{_pct(t.get('bucket_agreement'))} |",
    ]
    if card.get("per_pack"):
        lines += ["", "## By framework", "", "| Pack | Tasks | Bugs found | False alarms per task |", "| --- | --- | --- | --- |"]
        lines += [f"| {p} | {v['tasks']} | {_pct(v['recall']) if v['defects'] else '-'} | {v['false_positives_per_task']:.2f} |"
                  for p, v in card["per_pack"].items()]
    weak = sorted(((b, v) for b, v in card.get("per_bucket", {}).items()), key=lambda x: x[1]["recall"])
    if weak:
        lines += ["", "## By kind of bug (weakest first)", "", "| Bucket | Defects | Found |", "| --- | --- | --- |"]
        lines += [f"| {b.replace('_', ' ')} | {v['defects']} | {_pct(v['recall'])} |" for b, v in weak]
    rates = (card.get("stability") or {}).get("task_found_rate", {})
    missed = [(tid, r) for tid, r in rates.items() if r < 1 and tid in tasks and tasks[tid]["expected"]["defects"]]
    if missed:
        lines += ["", "## Missed or unstable", ""]
        for tid, r in sorted(missed, key=lambda x: x[1]):
            task = tasks[tid]
            d = task["expected"]["defects"][0]
            lines.append(f"- **{task['input']['title'][:90]}** ({task['_pack']}, {d['category'].replace('_', ' ')}, "
                         f"{d['severity']}): found in {r:.0%} of attempts. Task `{tid}`.")
    lines += ["", "## What this means", ""]
    tips = []
    if weak and weak[0][1]["recall"] < 0.8:
        b = weak[0][0]
        tips.append(f"Weakest area: **{b.replace('_', ' ')}** ({BUCKETS[b]}). Typical misses: "
                    f"{', '.join(x.replace('_', ' ') for x in tags_for(b)[:5])}. Add a checklist line for these to your review prompt or rules.")
    if t.get("clean_tasks") and t["clean_pass_rate"] < 0.6:
        tips.append(f"Noisy: it raises something on {1 - t['clean_pass_rate']:.0%} of clean PRs. Teams tune these out; "
                    "ask the reviewer to flag only problems the changed lines show, or raise its confidence threshold.")
    if t["parse_failures"]:
        tips.append(f"{t['parse_failures']} replies could not be read as JSON; check the reviewer's output format.")
    unstable = (card.get("stability") or {}).get("unstable_tasks", [])
    if unstable:
        tips.append(f"{len(unstable)} task(s) changed outcome between attempts: compare models with 3+ repeats.")
    if not tips:
        tips.append("Strong run. Try harder settings: the `test` split, `--context repo`, or more repeats.")
    lines += [f"- {x}" for x in tips]
    if leaderboard:
        same = [r for r in leaderboard if r.get("split") == sel.get("split") and r.get("context") == (sel.get("context") or "diff")]
        if same:
            lines += ["", "## Leaderboard (same split and mode)", "", "| Model | Bugs found | Clean pass | False alarms/task | Runs |",
                      "| --- | --- | --- | --- | --- |"]
            for r in sorted(same, key=lambda r: -r["recall"])[:10]:
                mark = " ← you" if r["model"] == card["model"] else ""
                lines.append(f"| {r['model']}{mark} | {_pct(r['recall'])} | {_pct(r.get('clean_pass_rate'))} | "
                             f"{r['false_positives_per_task']:.2f} | {r['runs']} |")
    return "\n".join(lines) + "\n"
