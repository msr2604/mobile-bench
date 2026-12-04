"""Blind re-check: label each task again without seeing its answer key, then compare.

Step 4 of the labelling protocol (docs/task-collection.md). For a mined bug task, a fresh model session
sees the PR diff and the later fix commit, never the key or the labeller's evidence note, and says where
the bug is. It matches when every key defect has a re-label in the same file, within two lines (of the
line or an alt line), in the same bucket. For a clean task, the re-check is a clean search by a model from
another family than the AI check's; it matches when that model finds nothing of medium or high severity.
Seeded tasks are skipped: their key is the planted change itself. Results go into labels.recheck; a
mismatch is never auto-fixed. A person reads it and fixes the key or keeps it with a note.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date
from pathlib import Path

from review_bench.core.packs import load_packs
from review_bench.core.prompt import number_diff
from review_bench.core.scoring import same_path
from review_bench.core.taxonomy import BUCKETS
from review_bench.core.tasks import load_tasks, rewrite_tasks
from review_bench.label.aicheck import CLEAN_PROMPT, clean_verdict, fix_diff, parse_clean

LINE_SLACK = 2

PROMPT = """You are labelling a task for a benchmark of AI code review of mobile apps ({framework}).
The PR below was merged and later turned out to contain a bug. A later commit fixed it; it is shown as evidence.
Find the bug or bugs in the PR diff that the later fix repairs. Point at the line in the PR diff where a
reviewer should have commented: use the new-file line numbers shown on the left of the PR diff, not the fix's.
Only list problems the fix actually repairs. If the fix also does unrelated work, ignore that part.

PR title: {title}
PR description: {description}

PR diff (new-file line numbers on the left):
{diff}

Later fix commit (message and diff):
{fix}

Buckets (pick one per bug):
{buckets}

Reply with JSON only:
{{"defects": [{{"file": "<path as in the PR diff>", "line": <int>, "bucket": "<bucket id>", "severity": "low|medium|high",
  "why": "<one sentence>"}}], "summary": "<one sentence>"}}"""


def prompt_for(task: dict, framework_name: str) -> str | None:
    if task["expected"].get("clean"):
        return CLEAN_PROMPT.format(framework=framework_name, title=task["input"]["title"],
                                   description=task["input"].get("description", ""), diff=number_diff(task["input"]["diff"]),
                                   also_valid="none")  # blind: the accepted nits are part of the key
    fix = fix_diff(task)
    if fix is None:
        return None
    buckets = "\n".join(f"- {b}: {desc}" for b, desc in BUCKETS.items())
    return PROMPT.format(framework=framework_name, title=task["input"]["title"], description=task["input"].get("description", ""),
                         diff=number_diff(task["input"]["diff"]), fix=fix, buckets=buckets)


def parse(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data.get("defects"), list) else None


def _near(found: dict, file: str, lines: list[int]) -> bool:
    try:
        line = int(found.get("line"))
    except (TypeError, ValueError):
        return False
    return same_path(str(found.get("file", "")), file) and any(abs(line - n) <= LINE_SLACK for n in lines)


def compare(key: list[dict], relabel: list[dict]) -> list[dict]:
    """Per key defect: did a re-label land on it (place), and in the same bucket (match)?"""
    out = []
    for i, d in enumerate(key):
        spots = [(d["file"], [d["line"], *d.get("alt_lines", [])])]
        spots += [(a["file"], [a["line"]]) for a in d.get("alt_locations", [])]
        hits = [f for f in relabel if any(_near(f, file, lines) for file, lines in spots)]
        out.append({"index": i, "place": bool(hits), "match": any(f.get("bucket") == d["category"] for f in hits),
                    "relabel_buckets": sorted({str(f.get("bucket")) for f in hits})})
    return out


async def check_one(model, task: dict, framework_name: str) -> dict:
    text = await asyncio.to_thread(prompt_for, task, framework_name)
    if text is None:
        return {"id": task["id"], "skipped": "no local clone of the source repo in work/ (needed to read the fix)"}
    last = ""
    for _ in range(2):
        try:
            out = await model.generate(text)
        except Exception as exc:  # noqa: BLE001 - one failed check must not stop the others
            last = f"model call failed: {str(exc)[:200]}"
            continue
        if task["expected"].get("clean"):
            data = parse_clean(out.completion)
            if data:
                return {"id": task["id"], "clean": True, "match": clean_verdict(data) == "agree", **data}
        else:
            data = parse(out.completion)
            if data:
                per = compare(task["expected"]["defects"], data["defects"])
                return {"id": task["id"], "match": all(p["match"] for p in per), "place": all(p["place"] for p in per),
                        "per_defect": per, **data}
        last = "model reply was not valid JSON"
    return {"id": task["id"], "skipped": f"{last} (twice)"}


async def check_all(model_name: str, tasks: list[dict], parallel: int = 3) -> list[dict]:
    from inspect_ai.model import get_model

    model = get_model(model_name)
    packs = load_packs()
    sem = asyncio.Semaphore(parallel)

    async def run(t):
        async with sem:
            return await check_one(model, t, packs[t["_pack"]].name)

    return await asyncio.gather(*(run(t) for t in tasks))


def select(split: str | None = None, ids: list[str] | None = None, clean: bool = False, force: bool = False) -> list[dict]:
    """Mined tasks of one kind (bug or clean) that have no re-check yet (or all of them with force)."""
    tasks = [t for t in load_tasks(split=split) if t["origin"] == "mined" and bool(t["expected"].get("clean")) == clean
             and (not ids or t["id"] in ids)]
    return tasks if force else [t for t in tasks if not t["labels"].get("recheck")]


def record(results: list[dict], model_name: str) -> int:
    """Write labels.recheck into each task, in place. Returns how many tasks were updated."""
    by_id = {r["id"]: r for r in results if "match" in r}

    def update(task: dict) -> bool:
        r = by_id.get(task["id"])
        if not r:
            return False
        rec = {"date": date.today().isoformat(), "match": r["match"], "model": model_name, "blind": True,
               "summary": r.get("summary", "")}
        if not r["match"]:
            rec.update({k: r[k] for k in ("per_defect", "defects", "defects_found") if k in r})
        task["labels"]["recheck"] = rec
        return True

    return rewrite_tasks(update)


def save_results(results: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    earlier = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    merged = {r["id"]: r for r in earlier}
    merged.update({r["id"]: r for r in results if "match" in r or r["id"] not in merged})
    out.write_text(json.dumps(list(merged.values()), indent=2) + "\n", encoding="utf-8")


def describe(r: dict) -> list[str]:
    if "skipped" in r:
        return [f"skipped   {r['id']}: {r['skipped']}"]
    word = "match" if r["match"] else ("place" if r.get("place") else "mismatch")  # place: right line, other bucket
    lines = [f"{word:<9} {r['id']}: {r.get('summary', '')}"]
    if r["match"]:
        return lines
    for d in r.get("defects_found", []):
        lines.append(f"          found {d.get('severity')} at {str(d.get('file', '')).split('/')[-1]}:{d.get('line')} - {d.get('why', '')}")
    for p in r.get("per_defect", []):
        if not p["match"]:
            lines.append(f"          key defect {p['index']}: {'right place, bucket ' + ','.join(p['relabel_buckets']) if p['place'] else 'not found'}")
    for d in r.get("defects", []) if not r.get("clean") else []:
        lines.append(f"          relabel {d.get('bucket')} at {str(d.get('file', '')).split('/')[-1]}:{d.get('line')} - {d.get('why', '')}")
    return lines
