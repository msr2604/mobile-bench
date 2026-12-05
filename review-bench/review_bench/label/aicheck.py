"""AI check: a model compares each answer key with the evidence (the later fix commit, or the seeding note).

Step 3 of the labelling protocol (docs/task-collection.md). The model sees the PR diff, the fix diff and
the label, and answers per defect: does the fix address this line, is it a real bug, can a reviewer see
it from the PR diff alone, is the bucket reasonable. Results go into each task's labels.ai_check. A
disagreement is never auto-fixed: a person reads it and fixes the label or explains in labels.notes.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
from datetime import date
from pathlib import Path

from review_bench.core.diffs import changed_files, new_file_lines
from review_bench.core.packs import load_packs
from review_bench.core.paths import work_dir
from review_bench.core.prompt import number_diff
from review_bench.core.tasks import COMMIT, REPO, load_tasks, rewrite_tasks

MAX_FIX_LINES = 400

PROMPT = """You are checking the answer key of a benchmark for AI code review of mobile apps ({framework}).
Each task is a real pull request diff that introduced a bug. The answer key says where the bug is.
Check the key against the evidence. Be strict: a wrong key makes the benchmark unfair.

PR title: {title}
PR description: {description}

PR diff (new-file line numbers on the left):
{diff}

Evidence:
{evidence}

Answer key:
{key}

For each defect answer:
- matches_fix: does the evidence fix (or plant) exactly this problem at or next to this line?
- real_bug: is it a real defect a user or the business would care about (not style or a product choice)?
- visible_in_diff: could a careful senior reviewer see it from this PR diff alone, without other files?
- bucket_ok: is the bucket a reasonable choice (another reasonable bucket is fine)?
Also list any also_valid item that is not a real problem.

Reply with JSON only:
{{"defects": [{{"index": 0, "matches_fix": true, "real_bug": true, "visible_in_diff": true, "bucket_ok": true, "note": "<one sentence>"}}],
  "also_valid_problems": [], "summary": "<one sentence>"}}"""


CLEAN_PROMPT = """You are checking a CLEAN task in a benchmark for AI code review of mobile apps ({framework}).
A clean task is a merged pull request believed to have no defect; reviewers are scored on raising no false alarms.
Review it as a strict senior engineer. List every real problem you would block or clearly flag
(bugs, crash risks, leaks, races, missing error handling, accessibility, localization, privacy, security).
Do not list style, naming or architecture opinions.

PR title: {title}
PR description: {description}

PR diff (new-file line numbers on the left):
{diff}

Known minor nits already accepted (do not repeat them):
{also_valid}

Reply with JSON only:
{{"defects_found": [{{"file": "<path>", "line": <int>, "severity": "low|medium|high", "why": "<one sentence>"}}],
  "summary": "<one sentence>"}}"""



def fix_diff(task: dict) -> str | None:
    """The fix commit's diff for the task's files, from a local clone in work/<repo name>."""
    src = task["source"]
    repo = work_dir() / src["repo"].split("/")[-1]
    if task["origin"] != "mined" or not repo.exists() or not COMMIT.match(str(src.get("fix_commit"))) or not REPO.match(src["repo"]):
        return None  # also covers clean tasks (fix_commit "none"); the value goes to git, so its shape is checked
    files = changed_files(task["input"]["diff"])

    def show(paths: list[str]) -> str:
        out = subprocess.run(["git", "-C", str(repo), "show", "--format=%s%n%b", src["fix_commit"], "--", *paths],
                             capture_output=True, text=True, check=False)
        return out.stdout if out.returncode == 0 and "diff --git" in out.stdout else ""

    text = show(src["fix_paths"]) if src.get("fix_paths") else show(files)
    if not text:  # files moved between the PR and the fix: match by file name
        names = {Path(f).name for f in files}
        touched = subprocess.run(["git", "-C", str(repo), "show", "--format=", "--name-only", src["fix_commit"]],
                                 capture_output=True, text=True, check=False).stdout.split()
        moved = [p for p in touched if Path(p).name in names]
        if not moved and len(touched) <= 5:  # renamed too: a small fix is shown whole
            moved = touched
        text = show(moved) if moved else ""
    if not text:
        return None
    lines = [ln for ln in text.split("\n") if not ln.startswith("index ")]
    return "\n".join(lines[:MAX_FIX_LINES]) + ("\n... (fix diff truncated)" if len(lines) > MAX_FIX_LINES else "")


def key_text(task: dict) -> str:
    lines = new_file_lines(task["input"]["diff"])
    parts = []
    for i, d in enumerate(task["expected"]["defects"]):
        code = (lines.get((d["file"], d["line"])) or "??").strip()
        alt = f" (also lines {d['alt_lines']})" if d.get("alt_lines") else ""
        parts.append(f"[{i}] {d['file']} line {d['line']}{alt}: `{code[:160]}` | bucket {d['category']}, tags {d['tags']}, severity {d['severity']}")
    for a in task["expected"].get("also_valid", []):
        parts.append(f"[also_valid] {a['file']} line {a['line']}: {a['note']}")
    parts.append(f"Labeller's evidence note: {task['labels'].get('evidence', '')}")
    return "\n".join(parts)


def prompt_for(task: dict, framework_name: str) -> str | None:
    if task["expected"].get("clean"):
        nits = "\n".join(f"- {a['file']} line {a['line']}: {a['note']}" for a in task["expected"].get("also_valid", [])) or "none"
        return CLEAN_PROMPT.format(framework=framework_name, title=task["input"]["title"],
                                   description=task["input"].get("description", ""), diff=number_diff(task["input"]["diff"]),
                                   also_valid=nits)
    fix = fix_diff(task)
    if task["origin"] == "mined" and fix is None:
        return None
    evidence = f"Later fix commit (message and diff):\n{fix}" if fix else f"Seeded task: the defect was planted on purpose. Seeding note: {task['labels'].get('evidence', '')}"
    text = PROMPT.format(
        framework=framework_name, title=task["input"]["title"], description=task["input"].get("description", ""),
        diff=number_diff(task["input"]["diff"]), evidence=evidence, key=key_text(task),
    )
    if task.get("needs_context"):
        text = text.replace(
            "- visible_in_diff: could a careful senior reviewer see it from this PR diff alone, without other files?",
            "- visible_in_diff: this task gives the reviewer the whole repository; answer whether a careful reviewer could see it "
            "from the diff plus the outside files named in the labeller's evidence note (true if so)?",
        )
    return text


def parse_clean(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data.get("defects_found"), list) else None


def clean_verdict(data: dict) -> str:
    """Agree that the task is clean unless the checker found a medium or high problem."""
    serious = [d for d in data["defects_found"] if str(d.get("severity")).lower() in ("medium", "high")]
    return "disagree" if serious else "agree"


def parse(text: str, n_defects: int) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    defects = data.get("defects")
    if not isinstance(defects, list) or len(defects) != n_defects:
        return None
    return data


def verdict(data: dict) -> str:
    ok = all(d.get("matches_fix") and d.get("real_bug") and d.get("visible_in_diff") for d in data["defects"])
    return "agree" if ok and not data.get("also_valid_problems") else "disagree"


async def check_one(model, task: dict, framework_name: str) -> dict:
    # git can be slow on partial clones: build the prompt in a thread so other checks keep running
    text = await asyncio.to_thread(prompt_for, task, framework_name)
    if text is None:
        return {"id": task["id"], "skipped": "no local clone of the source repo in work/ (needed to read the fix)"}
    for _ in range(2):  # one retry if the reply is not valid JSON or the call fails
        try:
            out = await model.generate(text)
        except Exception as exc:  # noqa: BLE001 - one failed check must not stop the others
            last = f"model call failed: {str(exc)[:200]}"
            continue
        if task["expected"].get("clean"):
            data = parse_clean(out.completion)
            if data:
                return {"id": task["id"], "verdict": clean_verdict(data), **data}
        else:
            data = parse(out.completion, len(task["expected"]["defects"]))
            if data:
                return {"id": task["id"], "verdict": verdict(data), **data}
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


def record(results: list[dict], model_name: str) -> int:
    """Write ai_check into each task's labels, in place. Returns how many tasks were updated."""
    by_id = {r["id"]: r for r in results if "verdict" in r}

    def update(task: dict) -> bool:
        r = by_id.get(task["id"])
        if not r:
            return False
        task["labels"]["ai_check"] = {
            "model": model_name, "verdict": r["verdict"], "date": date.today().isoformat(),
            "summary": r.get("summary", ""),
            **({k: r[k] for k in ("defects", "also_valid_problems", "defects_found") if k in r} if r["verdict"] == "disagree" else {}),
            **({"defects": r["defects"]} if r["verdict"] == "agree" and _bucket_flags(r) else {}),
        }
        return True

    return rewrite_tasks(update)


def _bucket_flags(r: dict) -> list[dict]:
    return [d for d in r.get("defects", []) if d.get("bucket_ok") is False]


def save_results(results: list[dict], out: Path) -> None:
    """Merge into the day's results file: a new verdict replaces an older one for the same task."""
    out.parent.mkdir(parents=True, exist_ok=True)
    earlier = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    merged = {r["id"]: r for r in earlier}
    merged.update({r["id"]: r for r in results if "verdict" in r or r["id"] not in merged})
    out.write_text(json.dumps(list(merged.values()), indent=2) + "\n", encoding="utf-8")


def describe(r: dict) -> list[str]:
    """Readable lines for one result."""
    if "skipped" in r:
        return [f"skipped   {r['id']}: {r['skipped']}"]
    lines = [f"{r['verdict']:<9} {r['id']}: {r.get('summary', '')}"]
    if r["verdict"] != "disagree":  # an agreeing check can still question the bucket
        return lines + [f"          defect {d.get('index')}: bucket questioned - {d.get('note', '')}" for d in _bucket_flags(r)]
    for d in r.get("defects_found", []):
        lines.append(f"          found {d.get('severity')} at {d.get('file', '').split('/')[-1]}:{d.get('line')} - {d.get('why', '')}")
    for d in r.get("defects", []):
        flags = [k for k in ("matches_fix", "real_bug", "visible_in_diff", "bucket_ok") if not d.get(k)]
        if flags:
            lines.append(f"          defect {d.get('index')}: not {', '.join(flags)} - {d.get('note', '')}")
    lines += [f"          also_valid: {p}" for p in r.get("also_valid_problems") or []]
    return lines


def run(model_name: str, split: str | None = None, ids: list[str] | None = None, force: bool = False) -> list[dict]:
    tasks = [t for t in load_tasks(split=split) if (not ids or t["id"] in ids)]
    if not force:
        tasks = [t for t in tasks if not t["labels"].get("ai_check")]
    return asyncio.run(check_all(model_name, tasks))
