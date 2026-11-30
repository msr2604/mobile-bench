"""Build a high-level impact report from all snapshots plus the hand-kept adopters log."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from review_bench.maintainer import home

ADOPTERS_TEMPLATE = """# Adopters and mentions

Hand-kept. One line per item, newest first. Keep a link or file as proof for each.

| Date | Type | Who / where | What happened | Proof |
| --- | --- | --- | --- | --- |
"""


def _daily_totals(snaps: list[dict], kind: str) -> tuple[int, int, str | None]:
    """Sum GitHub's daily traffic across overlapping 14-day windows without double counting."""
    days: dict[str, dict] = {}
    for s in snaps:
        for d in ((s.get("sources", {}).get("github") or {}).get(kind) or {}).get("daily", []):
            days[d["timestamp"][:10]] = d
    count = sum(d.get("count", 0) for d in days.values())
    uniques = sum(d.get("uniques", 0) for d in days.values())
    return count, uniques, min(days) if days else None


def build(root: Path | None = None) -> Path:
    root = root or home()
    files = sorted((root / "snapshots").glob("*.json"))
    snaps = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    adopters = root / "adopters.md"
    if not adopters.exists():
        root.mkdir(parents=True, exist_ok=True)
        adopters.write_text(ADOPTERS_TEMPLATE, encoding="utf-8")

    lines = [f"# Impact report ({date.today().isoformat()})", ""]
    if not snaps:
        lines += ["No snapshots yet. Run `review-bench maintainer collect` daily (GitHub keeps traffic for 14 days only)."]
    else:
        first, last = snaps[0].get("summary", {}), snaps[-1].get("summary", {})
        views, view_uniques, since = _daily_totals(snaps, "views")
        clones, clone_uniques, _ = _daily_totals(snaps, "clones")
        lines += [
            f"Tracked from {files[0].stem} to {files[-1].stem} ({len(snaps)} snapshots).",
            "",
            "## Headline numbers",
            "",
            "| Measure | Now | At first snapshot |",
            "| --- | --- | --- |",
        ]
        for key in sorted(set(first) | set(last)):
            lines.append(f"| {key.replace('_', ' ')} | {last.get(key, '-')} | {first.get(key, '-')} |")
        lines += [
            "",
            "## GitHub traffic (all days recorded)",
            "",
            f"- Views: {views} ({view_uniques} unique-visitor-days) since {since or '-'}",
            f"- Clones: {clones} ({clone_uniques} unique-cloner-days)",
        ]
        refs = (snaps[-1].get("sources", {}).get("github") or {}).get("referrers") or []
        if refs:
            lines += ["", "## Where visitors come from (last 14 days)", ""]
            lines += [f"- {r.get('referrer')}: {r.get('count')} views, {r.get('uniques')} unique" for r in refs[:10]]
        errors = snaps[-1].get("errors") or {}
        if errors:
            lines += ["", "## Sources that failed in the last snapshot", ""] + [f"- {k}: {v}" for k, v in errors.items()]
    log = adopters.read_text(encoding="utf-8")
    entries = [ln for ln in log.splitlines() if ln.startswith("| ") and not ln.startswith("| Date") and not ln.startswith("| ---")]
    lines += ["", "## Adopters, citations, talks and coverage", "", f"{len(entries)} logged in `adopters.md`.", ""]
    lines += entries[:30] and ["| Date | Type | Who / where | What happened | Proof |", "| --- | --- | --- | --- | --- |", *entries[:30]]
    out = root / "impact-report.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
