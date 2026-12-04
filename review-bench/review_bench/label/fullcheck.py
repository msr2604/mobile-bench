"""Full-diff check: find real problems in the code that only a task's full diff shows.

The trimmed diff was labelled; the rest of the PR was not. One model searches the full diff for real
problems outside the key (`hunt`), a model from another family judges each claim (`verify`), and the
claims both call real become also_valid entries (`record`), so a reviewer who finds them in a
`--context full` run is not counted as raising a false alarm. Results go into labels.full_check.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date

from review_bench.core.diffs import new_file_lines
from review_bench.core.packs import load_packs
from review_bench.core.prompt import number_diff
from review_bench.core.tasks import rewrite_tasks

HUNT = """You are checking a task in a benchmark for AI code review of mobile apps ({framework}).
Below is a whole merged pull request. Some problems in it are already known and labelled (listed below).
Review the rest as a strict senior engineer. List every OTHER real problem you would block or clearly flag
(bugs, crash risks, leaks, races, missing error handling, accessibility, localization, privacy, security).
Do not repeat the known problems. Do not list style, naming or architecture opinions, or guesses about code you cannot see.

PR title: {title}
PR description: {description}

PR diff (new-file line numbers on the left):
{diff}

Known problems (already labelled; do not repeat):
{known}

Reply with JSON only:
{{"defects_found": [{{"file": "<path>", "line": <int>, "severity": "low|medium|high", "why": "<one sentence>"}}],
  "summary": "<one sentence>"}}"""

VERIFY = """You are verifying claimed problems in a merged pull request of a mobile app ({framework}), for a code review benchmark.
Another reviewer claimed the problems listed below. For each one, decide from the diff whether it is a REAL problem that a
strict senior engineer would block or clearly flag (bug, crash risk, leak, race, missing error handling, accessibility,
localization, privacy, security), or NOT real (wrong reading of the code, guarded elsewhere in the diff, style, speculation
about code that is not shown). Be strict: if the diff does not show it is a problem, answer false.

PR title: {title}

PR diff (new-file line numbers on the left):
{diff}

Claimed problems:
{claims}

Reply with JSON only:
{{"verdicts": [{{"index": <int>, "real": true|false, "why": "<one sentence>"}}]}}"""


def _json(text: str, key: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start : end + 1])
    except (json.JSONDecodeError, ValueError):
        return None
    return data if isinstance(data.get(key), list) else None


async def _ask(model, text: str, key: str) -> dict | None:
    for _ in range(2):
        try:
            data = _json((await model.generate(text)).completion, key)
        except Exception:  # noqa: BLE001 - one failed call must not stop the others
            data = None
        if data:
            return data
    return None


def claims_to_check(task: dict, found: list[dict]) -> list[dict]:
    """Medium and high claims on lines the trimmed diff does not show (the trimmed part is labelled)."""
    shown = new_file_lines(task["input"]["diff"])
    out = []
    for d in found:
        try:
            spot = (str(d.get("file")), int(d.get("line")))
        except (TypeError, ValueError):
            continue
        if str(d.get("severity")).lower() in ("medium", "high") and spot not in shown:
            out.append(d)
    return out


async def check_one(hunter, verifier, task: dict, framework: str) -> dict:
    defects = task["expected"].get("defects", [])
    known = [f"- {d['file']}:{d['line']} ({d['category']})" for d in defects]
    known += [f"- {a['file']}:{a['line']} {a.get('note', '')}" for a in task["expected"].get("also_valid") or []]
    diff = number_diff(task["input"]["full_diff"])
    found = await _ask(hunter, HUNT.format(framework=framework, title=task["input"]["title"], description=task["input"].get("description", ""),
                                           diff=diff, known="\n".join(known) or "none (a clean PR)"), "defects_found")
    if found is None:
        return {"id": task["id"], "skipped": "hunt reply was not valid JSON (twice)"}
    claims = claims_to_check(task, found["defects_found"])
    if claims:
        listed = "\n".join(f"{i}. {c['file']}:{c['line']} ({c['severity']}) {c.get('why', '')}" for i, c in enumerate(claims))
        verdicts = await _ask(verifier, VERIFY.format(framework=framework, title=task["input"]["title"], diff=diff, claims=listed), "verdicts")
        if verdicts is None:
            return {"id": task["id"], "skipped": "verify reply was not valid JSON (twice)", "claims": claims}
        by_index = {v.get("index"): v for v in verdicts["verdicts"]}
        for i, c in enumerate(claims):
            c["second"] = by_index.get(i)
    return {"id": task["id"], "claims": claims}


async def check_all(hunter_name: str, verifier_name: str, tasks: list[dict], parallel: int = 2) -> list[dict]:
    from inspect_ai.model import get_model

    hunter, verifier = get_model(hunter_name), get_model(verifier_name)
    packs = load_packs()
    sem = asyncio.Semaphore(parallel)

    async def run(t):
        async with sem:
            return await check_one(hunter, verifier, t, packs[t["_pack"]].name)

    return await asyncio.gather(*(run(t) for t in tasks))


def record(results: list[dict], hunter_name: str, verifier_name: str) -> int:
    """Add the claims both models call real as also_valid, and write labels.full_check. Returns tasks updated."""
    by_id = {r["id"]: r for r in results if "skipped" not in r}

    def update(task: dict) -> bool:
        r = by_id.get(task["id"])
        if not r:
            return False
        also = task["expected"].setdefault("also_valid", [])
        have = {(a["file"], a["line"]) for a in also}
        new = [{"file": c["file"], "line": int(c["line"]),
                "note": f"Full diff only: {str(c.get('why', '')).strip()} (found by {hunter_name}, confirmed by {verifier_name})"}
               for c in r["claims"] if (c.get("second") or {}).get("real") and (c["file"], int(c["line"])) not in have]
        also.extend(new)
        if not also:
            task["expected"].pop("also_valid")
        task["labels"]["full_check"] = {"date": date.today().isoformat(), "model": hunter_name, "second_model": verifier_name,
                                        "added_also_valid": len(new)}
        return True

    return rewrite_tasks(update)
