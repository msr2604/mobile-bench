"""Load and validate tasks. Standard library only, so CI needs no installs."""

from __future__ import annotations

import json
from pathlib import Path

from review_bench.taxonomy import BUCKETS, TAGS

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "tasks"

FRAMEWORKS = {
    "compose": {"android"},
    "android_views": {"android"},
    "swiftui": {"ios"},
    "uikit": {"ios"},
    "flutter": {"android", "ios"},
    "react_native": {"android", "ios"},
}
CATEGORIES = set(BUCKETS)
SEVERITIES = {"low", "medium", "high"}
SPLITS = {"dev", "test", "heldout"}
ORIGINS = {"seeded", "mined"}
STATUSES = {"draft", "accepted"}
REQUIRED = ("id", "track", "framework", "platforms", "origin", "split", "source", "input", "expected", "labels")


def load_tasks(framework: str | None = None, split: str | None = None) -> list[dict]:
    files = [TASKS_DIR / f"{framework}.jsonl"] if framework else sorted(TASKS_DIR.glob("*.jsonl"))
    tasks = []
    for path in files:
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                task = json.loads(line)
                task["_file"], task["_line"] = path.name, line_no
                if split is None or task.get("split") == split:
                    tasks.append(task)
    return tasks


def _label_problems(labels: dict) -> list[str]:
    problems = []
    if not labels.get("labelled_by"):
        problems.append("labels.labelled_by is empty")
    status = labels.get("status", "draft")
    if status not in STATUSES:
        problems.append(f"unknown labels.status '{status}'")
    if status != "accepted":
        return problems
    if not labels.get("evidence"):
        problems.append("accepted task needs labels.evidence")
    ai = labels.get("ai_check") or {}
    if ai.get("verdict") not in {"agree", "disagree"} or not ai.get("model") or not ai.get("date"):
        problems.append("accepted task needs labels.ai_check with model, verdict, date")
    elif ai["verdict"] == "disagree" and not labels.get("notes"):
        problems.append("ai_check disagreed: explain in labels.notes")
    recheck = labels.get("recheck") or {}
    if recheck.get("match") is not True or not recheck.get("date"):
        problems.append("accepted task needs a matching labels.recheck")
    return problems


def validate_task(task: dict) -> list[str]:
    problems = [f"missing '{k}'" for k in REQUIRED if k not in task]
    if problems:
        return problems
    if task["track"] != "review":
        problems.append("track must be 'review'")
    fw = task["framework"]
    if fw not in FRAMEWORKS:
        problems.append(f"unknown framework '{fw}'")
    else:
        if Path(task["_file"]).stem != fw:
            problems.append(f"task is in {task['_file']} but framework is '{fw}'")
        bad = set(task["platforms"]) - FRAMEWORKS[fw]
        if bad:
            problems.append(f"platforms {sorted(bad)} not valid for {fw}")
    if task["origin"] not in ORIGINS:
        problems.append(f"unknown origin '{task['origin']}'")
    if task["split"] not in SPLITS:
        problems.append(f"unknown split '{task['split']}'")
    src = task["source"]
    if not src.get("repo") or not src.get("license"):
        problems.append("source.repo and source.license are required")
    if task["origin"] == "mined" and not (src.get("pr_commit") and src.get("fix_commit")):
        problems.append("mined tasks need source.pr_commit and source.fix_commit")
    problems += _label_problems(task["labels"])
    diff = task["input"].get("diff", "")
    defects = task["expected"].get("defects") or []
    if not defects:
        problems.append("expected.defects is empty")
    for d in defects:
        if d.get("category") not in CATEGORIES:
            problems.append(f"unknown category '{d.get('category')}'")
        tags = d.get("tags")
        if not isinstance(tags, list) or not 1 <= len(tags) <= 3:
            problems.append("defect needs 1-3 tags")
        else:
            for tag in tags:
                if tag not in TAGS:
                    problems.append(f"unknown tag '{tag}'")
                elif TAGS[tag][0] != d.get("category"):
                    problems.append(f"tag '{tag}' belongs to '{TAGS[tag][0]}', not '{d.get('category')}'")
        if d.get("severity") not in SEVERITIES:
            problems.append(f"unknown severity '{d.get('severity')}'")
        if not isinstance(d.get("line"), int) or d["line"] < 1:
            problems.append("defect line must be a positive integer")
        if d.get("file") and f"+++ b/{d['file']}" not in diff:
            problems.append(f"defect file '{d.get('file')}' is not a changed file in the diff")
    return problems
