"""Adjudicate alarms raised on clean tasks: is each one a real problem or noise?

Clean tasks score a reviewer on staying quiet, so every finding on them counts as noise, unless
it is a real problem we did not know about. This collects the findings from Inspect logs, groups
them by spot (task, file, nearby lines), and asks a judge model whether the spot holds a real
problem. Real ones can be added to the task's also_valid (`--apply`), so later runs do not count
them as noise. A person should read the real ones before applying; the judge is a model too.
"""

from __future__ import annotations

import asyncio
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from review_bench.core import scoring
from review_bench.core.diffs import changed_files
from review_bench.core.packs import load_packs
from review_bench.core.prompt import number_diff
from review_bench.core.tasks import load_tasks

SPOT_LINES = 4  # findings within the same 4-line window of a file are one spot

PROMPT = """You are judging alarms raised by AI code reviewers on a merged pull request to a mobile app ({framework}).
The PR is believed to have no defect. Several reviewers flagged the same spot. Decide whether the spot
holds a REAL problem a strict senior engineer would agree should be fixed (bug, crash risk, leak, race,
missing error handling, accessibility, localization, privacy, security), or whether the alarm is noise
(speculation, style, a misreading of the code, or something the diff shows is handled).

PR title: {title}
PR description: {description}

PR diff (new-file line numbers on the left):
{diff}

Spot: {file} around line {line}
What the reviewers said:
{alarms}

Reply with JSON only:
{{"verdict": "real" | "noise", "severity": "low|medium|high", "category": "<one of: {buckets}>",
  "note": "<one sentence: the problem if real, or why it is noise>"}}"""


def collect(log_paths: list[str]) -> list[dict]:
    """Group unexcused findings on clean tasks into spots."""
    from inspect_ai.log import read_eval_log

    tasks = {t["id"]: t for t in load_tasks() if t["expected"].get("clean")}
    spots: dict[tuple, list] = defaultdict(list)
    for path in log_paths:
        log = read_eval_log(path)
        mode = (log.eval.task_args or {}).get("context") or "diff"
        for s in log.samples or []:
            task = tasks.get(str(s.id))
            if not task or not s.output:
                continue
            for f in scoring.parse_findings(s.output.completion)[0]:
                if any(scoring.is_also_valid(f, a) for a in task["expected"].get("also_valid", [])):
                    continue
                try:
                    line = int(f.get("line"))
                except (TypeError, ValueError):
                    continue
                name = str(f.get("file", "")).split("/")[-1]
                spots[(task["id"], name, line // SPOT_LINES)].append({
                    "model": log.eval.model, "mode": mode, "line": line, "severity": f.get("severity"),
                    "category": f.get("category"), "why": f.get("why", ""),
                })
    out = []
    for (task_id, name, _), alarms in spots.items():
        full = next((p for p in changed_files(tasks[task_id]["input"]["diff"]) if p.split("/")[-1] == name), None)
        if not full:
            continue  # a finding on a file that is not in the diff cannot become also_valid
        lines = sorted(a["line"] for a in alarms)
        out.append({"task": task_id, "file": full, "line": lines[len(lines) // 2], "alarms": alarms})
    return out


async def judge_all(model_name: str, spots: list[dict], parallel: int = 3) -> list[dict]:
    from inspect_ai.model import get_model

    from review_bench.core.taxonomy import BUCKETS

    model = get_model(model_name)
    tasks = {t["id"]: t for t in load_tasks()}
    packs = load_packs()
    sem = asyncio.Semaphore(parallel)

    async def one(spot):
        t = tasks[spot["task"]]
        alarms = "\n".join(f"- ({a['model'].split('/')[-1]}, {a['mode']}, line {a['line']}, {a['severity']}) {a['why']}" for a in spot["alarms"])
        text = PROMPT.format(framework=packs[t["_pack"]].name, title=t["input"]["title"], description=t["input"].get("description", ""),
                             diff=number_diff(t["input"]["diff"]), file=spot["file"], line=spot["line"], alarms=alarms,
                             buckets=", ".join(BUCKETS))
        async with sem:
            for _ in range(2):
                try:
                    reply = (await model.generate(text)).completion
                    data = json.loads(reply[reply.find("{"): reply.rfind("}") + 1])
                    if data.get("verdict") in ("real", "noise"):
                        if data.get("category") not in BUCKETS:
                            data["category"] = Counter(a["category"] for a in spot["alarms"]).most_common(1)[0][0]
                        return {**spot, **data, "judge": model_name}
                except Exception:  # noqa: BLE001 - retry once, then report as unjudged
                    continue
        return {**spot, "verdict": "unjudged", "judge": model_name}

    return await asyncio.gather(*(one(s) for s in spots))


def apply(judged: list[dict]) -> int:
    """Add real spots to their task's also_valid. Returns how many were added."""
    real = [j for j in judged if j["verdict"] == "real"]
    added = 0
    for pack in load_packs().values():
        if not pack.tasks_file.exists():
            continue
        lines = pack.tasks_file.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            task = json.loads(line)
            for j in (r for r in real if r["task"] == task["id"]):
                also = task["expected"].setdefault("also_valid", [])
                if any(a["file"] == j["file"] and abs(a["line"] - j["line"]) <= scoring.LINE_TOLERANCE for a in also):
                    continue
                also.append({"file": j["file"], "line": j["line"], "category": j["category"],
                             "note": f"{j['note']} (found by reviewers; judged real by {j['judge']} on {date.today().isoformat()})"})
                added += 1
            lines[i] = json.dumps(task, ensure_ascii=False)
        pack.tasks_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return added


def save(judged: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(judged, indent=2) + "\n", encoding="utf-8")
