"""Load, select and validate tasks. A task lives in its pack's `tasks.jsonl`, one per line."""

from __future__ import annotations

import json
import re
from pathlib import Path

from review_bench.core.diffs import changed_files, new_file_lines
from review_bench.core.packs import Pack, select_packs
from review_bench.core.taxonomy import BUCKETS, TAGS

SEVERITIES = {"low", "medium", "high"}
SPLITS = {"dev", "test", "heldout"}
ORIGINS = {"seeded", "mined"}
STATUSES = {"draft", "accepted"}
REQUIRED = ("id", "track", "framework", "platforms", "origin", "split", "source", "input", "expected", "labels")


def rewrite_tasks(update) -> int:
    """Rewrite every pack's tasks.jsonl in place. update(task) returns True when it changed the task.
    Untouched lines are written back byte for byte. Returns how many tasks changed."""
    from review_bench.core.packs import load_packs

    changed = 0
    for pack in load_packs().values():
        if not pack.tasks_file.exists():
            continue
        lines = pack.tasks_file.read_text(encoding="utf-8").rstrip("\n").split("\n")  # not splitlines(): a diff may hold U+2028
        dirty = False
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            task = json.loads(line)
            if update(task):
                lines[i] = json.dumps(task, ensure_ascii=False)
                changed += 1
                dirty = True
        if dirty:
            pack.tasks_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return changed


def load_tasks(
    packs: list[str] | None = None,
    platform: str | None = None,
    split: str | None = None,
    buckets: list[str] | None = None,
    root: Path | None = None,
    context: str | None = None,
    ids: list[str] | None = None,
    exclude_licenses: list[str] | None = None,
) -> list[dict]:
    """Tasks from the chosen packs. Private keys `_pack`, `_file`, `_line` are added.

    context: None = every task; "diff" = tasks a reviewer can solve from the diff alone
    (skips needs_context tasks); "full" = the same tasks, with input.diff replaced by the whole PR
    (input.full_diff) where the task has one; "repo" = every task (the reviewer can read the repository)."""
    if buckets:
        unknown = set(buckets) - set(BUCKETS)
        if unknown:
            raise ValueError(f"unknown bucket(s) {sorted(unknown)}; available: {list(BUCKETS)}")
    tasks = []
    for pack in select_packs(packs, platform, root):
        if not pack.tasks_file.exists():
            continue
        with pack.tasks_file.open(encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                task = json.loads(line)
                task["_pack"], task["_file"], task["_line"] = pack.id, str(pack.tasks_file), line_no
                if split and task.get("split") != split:
                    continue
                if platform and platform not in task.get("platforms", []):
                    continue
                if buckets and not any(d.get("category") in buckets for d in task["expected"]["defects"]):
                    continue
                if context in ("diff", "full") and task.get("needs_context"):
                    continue
                if context == "full" and task["input"].get("full_diff"):
                    task["input"]["diff"] = task["input"].pop("full_diff")
                if ids and task["id"] not in ids:
                    continue
                if exclude_licenses and task["source"].get("license") in exclude_licenses:
                    continue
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
    if not recheck.get("date") or recheck.get("match") not in (True, False):
        problems.append("accepted task needs labels.recheck with date and match")
    elif recheck["match"] is False and not labels.get("notes"):
        problems.append("recheck did not match: fix the key or explain in labels.notes")
    return problems


REPO = re.compile(r"^[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")


def git_ref(task: dict, key: str) -> str:
    """source.pr_commit or source.fix_commit, only if it is a plain commit hash (it goes to a git command)."""
    value = task["source"].get(key)
    if not isinstance(value, str) or not COMMIT.match(value) or not REPO.match(str(task["source"].get("repo"))):
        raise ValueError(f"{task.get('id')}: source.{key} or source.repo is not a plain commit hash / owner/name")
    return value


def validate_task(task: dict, pack: Pack) -> list[str]:
    problems = [f"missing '{k}'" for k in REQUIRED if k not in task]
    if problems:
        return problems
    if task["track"] != "review":
        problems.append("track must be 'review'")
    if task["framework"] != pack.id:
        problems.append(f"task is in pack '{pack.id}' but framework is '{task['framework']}'")
    bad = set(task["platforms"]) - set(pack.platforms)
    if bad or not task["platforms"]:
        problems.append(f"platforms {sorted(bad)} not valid for {pack.id}")
    if task["origin"] not in ORIGINS:
        problems.append(f"unknown origin '{task['origin']}'")
    if task["split"] not in SPLITS:
        problems.append(f"unknown split '{task['split']}'")
    src = task["source"]
    if not src.get("repo") or not src.get("license"):
        problems.append("source.repo and source.license are required")
    if task["origin"] == "mined" and not (src.get("pr_commit") and src.get("fix_commit")):
        problems.append("mined tasks need source.pr_commit and source.fix_commit")
    if task["origin"] == "mined":  # these values are passed to git, so their shape is checked, not trusted
        if not REPO.match(str(src.get("repo"))):
            problems.append("source.repo must look like owner/name")
        if not COMMIT.match(str(src.get("pr_commit"))):
            problems.append("source.pr_commit must be a commit hash")
        if src.get("fix_commit") != "none" and not COMMIT.match(str(src.get("fix_commit"))):
            problems.append("source.fix_commit must be a commit hash or 'none'")
        paths = changed_files(task["input"].get("diff", "")) + changed_files(task["input"].get("full_diff") or "")
        paths += list(src.get("fix_paths") or [])
        if any(not isinstance(f, str) or f.startswith(("-", "/")) or ".." in f.split("/") for f in paths):
            problems.append("file paths must be relative, stay inside the repository and not start with '-'")
    problems += _label_problems(task["labels"])
    diff = task["input"].get("diff", "")
    if not task["input"].get("title") or not diff:
        problems.append("input.title and input.diff are required")
    defects = task["expected"].get("defects") or []
    if task["expected"].get("clean"):
        if defects:
            problems.append("a clean task must have no defects")
        if not task["labels"].get("evidence"):
            problems.append("a clean task needs labels.evidence saying why it is believed defect-free")
    elif not defects:
        problems.append("expected.defects is empty (set expected.clean for a task with no defect)")
    if "needs_context" in task and not isinstance(task["needs_context"], bool):
        problems.append("needs_context must be true or false")
    for d in defects:
        if d.get("category") not in BUCKETS:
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
        for loc in d.get("alt_locations", []):
            if not isinstance(loc.get("line"), int) or f"+++ b/{loc.get('file')}" not in diff:
                problems.append(f"alt_locations entry {loc} must name a changed file and a line")
        alt = d.get("alt_lines", [])
        if not isinstance(alt, list) or not all(isinstance(n, int) and n > 0 for n in alt):
            problems.append("alt_lines must be a list of positive integers")
        if not d.get("file"):
            problems.append("defect needs a file")
        elif f"+++ b/{d['file']}" not in diff:
            problems.append(f"defect file '{d.get('file')}' is not a changed file in the diff")
    full = task["input"].get("full_diff")
    if full:
        old, new = new_file_lines(diff), new_file_lines(full)
        if any((new.get(k) or "")[1:] != v[1:] for k, v in old.items()):
            problems.append("input.full_diff must contain every line of input.diff, at the same new-file line")
    for a in task["expected"].get("also_valid") or []:
        if not a.get("note"):
            problems.append("also_valid items need a note saying what the problem is")
        if a.get("category") and a["category"] not in BUCKETS:
            problems.append(f"also_valid has unknown category '{a['category']}'")
        if not isinstance(a.get("line"), int) or a["line"] < 1:
            problems.append("also_valid line must be a positive integer")
        if f"+++ b/{a.get('file')}" not in diff and f"+++ b/{a.get('file')}" not in (full or ""):
            problems.append(f"also_valid file '{a.get('file')}' is not a changed file in the diff or full diff")
    return problems


def validate_all(root: Path | None = None) -> tuple[list[dict], list[str]]:
    """Every task in every pack. Returns (tasks, problem lines)."""
    from review_bench.core.packs import load_packs

    packs = load_packs(root)
    tasks = load_tasks(root=root)
    problems, seen = [], set()
    for t in tasks:
        found = validate_task(t, packs[t["_pack"]])
        if t.get("id") in seen:
            found.append(f"duplicate id '{t.get('id')}'")
        seen.add(t.get("id"))
        problems += [f"packs/{t['_pack']}/tasks.jsonl:{t['_line']} [{t.get('id')}] {p}" for p in found]
    return tasks, problems
