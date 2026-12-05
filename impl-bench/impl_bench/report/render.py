"""Markdown summaries of run cards."""

from __future__ import annotations

from impl_bench.core.tasks import LABELS


def pct(x) -> str:
    return "-" if x is None else f"{x:.0%}"


FILTERS = ("framework", "ids", "platform")


def is_full(card: dict) -> bool:
    """A run over a whole split, with nothing filtered out or skipped."""
    return not card.get("partial") and not any(card["selection"].get(k) for k in FILTERS)


def latest_per_agent(cards: list[dict]) -> list[dict]:
    """The newest full run for each agent, model, shell setting and split, best first."""
    newest = {}
    for c in sorted((c for c in cards if is_full(c)), key=lambda c: c["created"]):
        a = c["agent"]
        newest[(a["kind"], a["model"], a["shell"], c["selection"].get("split"))] = c
    return sorted(newest.values(), key=lambda c: -(c["totals"]["resolve_rate"] or 0))


def scope(card: dict) -> str:
    sel = card["selection"]
    parts = [f"{k} {','.join(v) if isinstance(v, list) else v}" for k in FILTERS if (v := sel.get(k))]
    if card.get("partial"):
        parts.append("partial")
    return "; ".join(parts) or "full"


def table(cards: list[dict]) -> str:
    frameworks = sorted({fw for c in cards for fw in c["totals"]["by_framework"]})
    head = ["Agent", "Split", "Scope", "Resolved", "Tasks", "Attempts", *(LABELS.get(f, f) for f in frameworks)]
    rows = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    for c in cards:
        t, a = c["totals"], c["agent"]
        name = f"{a['kind']} {a['model']}".strip() + ("" if a["shell"] else " (no shell)")
        rows.append("| " + " | ".join([name, c["selection"].get("split") or "-", scope(c), pct(t["resolve_rate"]),
                                       str(t["tasks"]), str(t["attempts"]),
                                       *(pct(t["by_framework"].get(f)) for f in frameworks)]) + " |")
    return "\n".join(rows)


def card_summary(card: dict) -> str:
    t = card["totals"]
    errors = t.get("errors", 0)
    lines = [f"resolved {pct(t['resolve_rate'])} of {t['attempts'] - errors} scored attempts; "
             f"{t['solved_at_least_once']} of {t['tasks']} tasks solved at least once",
             "by platform: " + (", ".join(f"{p} {pct(v)}" for p, v in t["by_platform"].items()) or "-"),
             f"build failures {t['build_failures']}, empty patches {t['empty_patches']}, "
             f"agent timeouts {t['agent_timeouts']}, errors {errors}"]
    if errors:
        lines.append(f"{errors} attempts ended in an error (see error.txt in each attempt folder); "
                     "they are not in the resolve rate")
    if card.get("skipped"):
        lines.append(f"skipped {len(card['skipped'])} task platforms this machine cannot run (card marked partial)")
    if not card["agent"].get("tested_adapter"):
        lines.append(f"note: the {card['agent']['kind']} adapter has not been checked end to end yet")
    return "\n".join(lines)
