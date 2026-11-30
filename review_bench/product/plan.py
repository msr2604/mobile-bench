"""Turn evidence into pain points, opportunities and a next-version plan.

Rules give a plan that is always available and traceable. With a model, an agent
reads the same evidence and writes a fuller plan; the rule findings are passed in
so it cannot ignore them. Either way the output is a draft for a person to decide on.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date

from review_bench.core.taxonomy import BUCKETS


def rule_findings(ev: dict) -> dict:
    cov, use, q, les = ev["coverage"], ev["usage"], ev["quality"], ev["lessons"]
    pains, opps, value = [], [], []

    short = {p: n for p, n in cov["per_pack"].items() if n < cov["target_per_pack"]}
    if short:
        pains.append(f"Packs below {cov['target_per_pack']} tasks: " + ", ".join(f"{p} ({n})" for p, n in sorted(short.items(), key=lambda x: x[1])))
    if cov["empty_cells"]:
        pains.append(f"{cov['empty_cells']} of {cov['total_cells']} pack x bucket cells have no task, so results there mean nothing yet.")
    drafts = cov["label_status"].get("draft", 0)
    if drafts:
        pains.append(f"{drafts} of {cov['tasks']} tasks are still draft labels (not AI-checked and re-checked).")
    if cov["origin"].get("mined", 0) < cov["tasks"] * 0.5:
        pains.append(f"Only {cov['origin'].get('mined', 0)} mined tasks; the plan is about 60% mined from real history.")
    if q.get("parse_failure_rate"):
        pains.append(f"{q['parse_failure_rate']:.0%} of latest-run replies could not be parsed.")
    if use["runs"] == 0:
        pains.append("No runs recorded yet, so there is no evidence on reviewer quality or on usage.")
    for lesson in les["top"]:
        if lesson["status"] == "proposed" and lesson["seen"] >= 3:
            pains.append(f"Recurring proposed lesson not yet decided: '{lesson['title']}' (seen {lesson['seen']}).")

    weak = sorted(((b, r) for b, r in q.get("bucket_recall", {}).items() if r < 0.5), key=lambda x: x[1])
    for b, r in weak:
        value.append(f"Reviewers catch only {r:.0%} of {b.replace('_', ' ')} defects: a clear, quotable finding for tool makers and mobile teams.")
    unused = [p for p in cov["per_pack"] if p not in use["runs_per_pack"]]
    if use["runs"] and unused:
        opps.append("Packs never run yet: " + ", ".join(unused) + ".")
    if len(use["runs_per_model"]) < 3:
        opps.append("Fewer than 3 reviewers compared; a leaderboard needs the main tools side by side.")
    if not ev.get("adoption"):
        opps.append("No adoption data yet; start daily maintainer snapshots before the public release (some counts expire after 14 days).")
    if "learned" not in use["variants"]:
        opps.append("The 'learned' variant has not been run; comparing it with 'base' shows whether lessons help.")
    return {"pain_points": pains, "opportunities": opps, "value": value}


def render(ev: dict, findings: dict, agent_text: str | None = None) -> str:
    cov, use = ev["coverage"], ev["usage"]
    lines = [
        f"# Next-version plan (draft, {date.today().isoformat()})",
        "",
        "Drafted from run cards, lessons, coverage and feedback. A person decides what goes in.",
        "",
        "## Where things stand",
        "",
        f"- Tasks: {cov['tasks']} ({', '.join(f'{p} {n}' for p, n in cov['per_pack'].items())}); labels {cov['label_status']}; origin {cov['origin']}.",
        f"- Runs recorded: {use['runs']}; models: {', '.join(m for m in use['runs_per_model'] if m) or 'none'}.",
    ]
    if ev["quality"]["bucket_recall"]:
        lines.append("- Bucket recall (latest run per model): " + ", ".join(f"{b} {r:.0%}" for b, r in ev["quality"]["bucket_recall"].items()))
    if ev.get("adoption"):
        lines.append(f"- Adoption snapshot {ev['adoption']['date']}: {ev['adoption']['summary']}")
    for title, key in (("Pain points", "pain_points"), ("Opportunities", "opportunities"), ("More value for users", "value")):
        lines += ["", f"## {title}", ""] + ([f"- {x}" for x in findings[key]] or ["- None found by the rules."])
    if agent_text:
        lines += ["", "## Agent plan", "", agent_text.strip()]
    else:
        lines += ["", "## Proposed next version", "", "- Run with `--model` for an agent-written plan, or decide from the lists above."]
    return "\n".join(lines) + "\n"


AGENT_PROMPT = """You are the product lead for an open benchmark of AI code review on mobile apps.
It covers Android (Jetpack Compose, Views), iOS (SwiftUI, UIKit), Flutter and React Native, with these defect buckets: {buckets}.
Its users: mobile teams choosing review tools, makers of AI review tools, and researchers.

Evidence (JSON):
{evidence}

Rule-based findings (JSON):
{findings}

Write the plan for the next version in Markdown with these sections:
1. Biggest pain points (cite the evidence for each)
2. New opportunities
3. How to give users more value
4. Next version scope: at most 5 items, each with why, effort (S/M/L) and how we will know it worked
5. What we will not do yet, and why
Be concrete and short. Do not invent numbers that are not in the evidence."""


async def _agent(model_name: str, ev: dict, findings: dict) -> str:
    from inspect_ai.model import get_model

    model = get_model(model_name)
    out = await model.generate(AGENT_PROMPT.format(
        buckets=", ".join(BUCKETS), evidence=json.dumps(ev, indent=1)[:20000], findings=json.dumps(findings, indent=1),
    ))
    return out.completion


def make_plan(ev: dict, model_name: str | None = None) -> str:
    findings = rule_findings(ev)
    agent_text = asyncio.run(_agent(model_name, ev, findings)) if model_name else None
    return render(ev, findings, agent_text)
