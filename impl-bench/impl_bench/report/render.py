"""Markdown summaries of run cards."""

from __future__ import annotations

from impl_bench.core.tasks import LABELS


def pct(x) -> str:
    return "-" if x is None else f"{x:.0%}"


def latest_per_agent(cards: list[dict]) -> list[dict]:
    """The newest card for each agent and model, best first."""
    newest = {}
    for c in sorted(cards, key=lambda c: c["created"]):
        newest[(c["agent"]["kind"], c["agent"]["model"], c["selection"].get("split"))] = c
    return sorted(newest.values(), key=lambda c: -(c["totals"]["resolve_rate"] or 0))


def table(cards: list[dict]) -> str:
    frameworks = sorted({fw for c in cards for fw in c["totals"]["by_framework"]})
    head = ["Agent", "Split", "Resolved", "Tasks", "Attempts", *(LABELS.get(f, f) for f in frameworks)]
    rows = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    for c in cards:
        t, a = c["totals"], c["agent"]
        name = f"{a['kind']} {a['model']}".strip() + ("" if a["shell"] else " (no shell)")
        rows.append("| " + " | ".join([name, c["selection"].get("split") or "-", pct(t["resolve_rate"]),
                                       str(t["tasks"]), str(t["attempts"]),
                                       *(pct(t["by_framework"].get(f)) for f in frameworks)]) + " |")
    return "\n".join(rows)


def card_summary(card: dict) -> str:
    t = card["totals"]
    lines = [f"resolved {pct(t['resolve_rate'])} of {t['attempts']} attempts; "
             f"{t['solved_at_least_once']} of {t['tasks']} tasks solved at least once",
             "by platform: " + (", ".join(f"{p} {pct(v)}" for p, v in t["by_platform"].items()) or "-"),
             f"build failures {t['build_failures']}, empty patches {t['empty_patches']}, "
             f"agent timeouts {t['agent_timeouts']}"]
    if card.get("skipped"):
        lines.append(f"skipped {len(card['skipped'])} task platforms this machine cannot run (card marked partial)")
    if not card["agent"].get("tested_adapter"):
        lines.append(f"note: the {card['agent']['kind']} adapter has not been checked end to end yet")
    return "\n".join(lines)
