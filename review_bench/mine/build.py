"""Build a mined task from a commit, and show the code at every labelled line so the label can be checked.

Spec (JSON):
{
  "id": "swiftui-wikipedia-...", "framework": "swiftui", "platforms": ["ios"], "split": "test",
  "repo_dir": "work/wikipedia-ios", "repo": "wikimedia/wikipedia-ios", "license": "MIT",
  "pr_commit": "abc123", "fix_commit": "def456",
  "files": [{"path": "Wikipedia/Code/Foo.swift", "hunks": ["@@ -10,6 +10,9"]}],   # hunks optional: keep all
  "title": "...", "description": "...",
  "defects": [{"category": "...", "tags": ["..."], "file": "...", "line": 42, "severity": "medium"}],
  "also_valid": [{"file": "...", "line": 50, "category": "...", "note": "..."}],
  "evidence": "fix_commit def456 changes line 42: ..."
}
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from review_bench.core.packs import load_packs
from review_bench.core.tasks import validate_task

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")


def file_diff(repo_dir: str, commit: str, path: str, hunks: list[str] | None = None) -> str:
    out = subprocess.run(["git", "-C", repo_dir, "show", "--format=", commit, "--", path],
                         capture_output=True, text=True, check=True).stdout.rstrip("\n")
    if not out:
        raise ValueError(f"{commit} does not change {path}")
    out = "\n".join(line for line in out.splitlines() if not line.startswith("index "))
    if hunks:
        head, *parts = re.split(r"(?m)^(?=@@ )", out)
        kept = [p for p in parts if any(p.startswith(h) for h in hunks)]
        if len(kept) != len(hunks):
            raise ValueError(f"{path}: matched {len(kept)} of {len(hunks)} hunks")
        out = head + "".join(kept).rstrip("\n")
    return out


def new_file_lines(diff: str) -> dict[tuple[str, int], str]:
    """(path, new-file line) -> diff line, for context and added lines."""
    lines, path, n = {}, None, None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            path, n = line[6:], None
            continue
        m = HUNK.match(line)
        if m:
            n = int(m.group(1))
            continue
        if n is None or line.startswith(("-", "diff --git", "--- ", "\\")):
            continue
        lines[(path, n)] = line
        n += 1
    return lines


def build(spec: dict) -> tuple[dict, list[str]]:
    """Return (task, report lines). Raises on invalid tasks."""
    diff = "\n".join(file_diff(spec["repo_dir"], spec["pr_commit"], f["path"], f.get("hunks")) for f in spec["files"])
    task = {
        "id": spec["id"], "track": "review", "framework": spec["framework"], "platforms": spec["platforms"],
        "origin": "mined", "split": spec.get("split", "test"),
        "source": {"repo": spec["repo"], "license": spec["license"], "pr_commit": spec["pr_commit"], "fix_commit": spec["fix_commit"]},
        "input": {"title": spec["title"], "description": spec.get("description", ""), "diff": diff},
        "expected": {"defects": spec["defects"], **({"also_valid": spec["also_valid"]} if spec.get("also_valid") else {})},
        "labels": {"labelled_by": spec.get("labelled_by", "msr2604"), "status": "draft", "evidence": spec["evidence"]},
    }
    pack = load_packs()[spec["framework"]]
    task["_file"], task["_line"], task["_pack"] = str(pack.tasks_file), 0, pack.id
    problems = validate_task(task, pack)
    for k in ("_file", "_line", "_pack"):
        task.pop(k)
    lines = new_file_lines(diff)
    report = [f"{spec['id']}: {len(diff.splitlines())} diff lines"]
    for kind, items in (("defect", spec["defects"]), ("also_valid", spec.get("also_valid", []))):
        for d in items:
            for n, label in [(d["line"], kind), *((a, "alt") for a in d.get("alt_lines", []))]:
                code = lines.get((d["file"], n))
                if code is None:
                    problems.append(f"{label} line {n} is not a context or added line of {d['file']} in the diff")
                report.append(f"  {label:<10} {n:>5} | {(code or '??').strip()[:110]}")
    if problems:
        raise ValueError("; ".join(problems))
    return task, report


def append(task: dict, out: Path) -> None:
    existing = out.read_text(encoding="utf-8") if out.exists() else ""
    if f'"id": "{task["id"]}"' in existing:
        raise ValueError(f"{task['id']} already in {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(existing + json.dumps(task, ensure_ascii=False) + "\n", encoding="utf-8")
