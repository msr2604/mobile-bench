"""Build a mined task from a commit, and show the code at every labelled line so the label can be checked.

Spec (JSON):
{
  "id": "swiftui-wikipedia-...", "framework": "swiftui", "platforms": ["ios"], "split": "test",
  "repo_dir": "work/wikipedia-ios", "repo": "wikimedia/wikipedia-ios", "license": "MIT",
  "pr_commit": "abc123", "fix_commit": "def456",
  "fix_paths": ["path/after/move.swift"],   # optional: where the fix lands, if the file moved after the PR
  "files": [{"path": "Wikipedia/Code/Foo.swift", "hunks": ["@@ -10,6 +10,9"]}],   # hunks optional: keep all
  "title": "...", "description": "...",
  "defects": [{"category": "...", "tags": ["..."], "file": "...", "line": 42, "severity": "medium"}],
  "also_valid": [{"file": "...", "line": 50, "category": "...", "note": "..."}],
  "evidence": "fix_commit def456 changes line 42: ...",
  "decoy": "..."   # optional, clean tasks: the code that looks wrong, where (file:line), and why it is correct
}
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from review_bench.core.diffs import lines, new_file_lines
from review_bench.core.packs import load_packs
from review_bench.core.tasks import validate_task
from review_bench.mine.full import scrub


def file_diff(repo_dir: str, commit: str, path: str, hunks: list[str] | None = None) -> str:
    out = subprocess.run(["git", "-C", repo_dir, "show", "--format=", commit, "--", path],
                         capture_output=True, check=True).stdout.decode("utf-8", errors="replace").rstrip("\n")
    if not out:
        raise ValueError(f"{commit} does not change {path}")
    out = scrub("\n".join(line for line in lines(out) if not line.startswith("index ")))
    if hunks:
        head, *parts = re.split(r"(?m)^(?=@@ )", out)
        def ranges(header: str) -> str | None:  # "@@ -10,6 +10,9 @@ fun x()" -> "-10,6 +10,9"
            m = re.match(r"@@ (-\d+(?:,\d+)? \+\d+(?:,\d+)?)", header)
            return m.group(1) if m else None

        wanted = {ranges(h) for h in hunks}
        kept = [p for p in parts if ranges(p) in wanted]
        if len(kept) != len(hunks):
            raise ValueError(f"{path}: matched {len(kept)} of {len(hunks)} hunks")
        out = head + "".join(kept).rstrip("\n")
    return out


def build(spec: dict) -> tuple[dict, list[str]]:
    """Return (task, report lines). Raises on invalid tasks."""
    diff = "\n".join(file_diff(spec["repo_dir"], spec["pr_commit"], f["path"], f.get("hunks")) for f in spec["files"])
    task = {
        "id": spec["id"], "track": "review", "framework": spec["framework"], "platforms": spec["platforms"],
        "origin": "mined", "split": spec.get("split", "test"),
        "source": {"repo": spec["repo"], "license": spec["license"], "pr_commit": spec["pr_commit"], "fix_commit": spec["fix_commit"],
                   **({"fix_paths": spec["fix_paths"]} if spec.get("fix_paths") else {})},
        "input": {"title": spec["title"], "description": spec.get("description", ""), "diff": diff},
        "expected": {"defects": spec.get("defects", []), **({"clean": True} if spec.get("clean") else {}),
                     **({"also_valid": spec["also_valid"]} if spec.get("also_valid") else {})},
        "labels": {"labelled_by": spec.get("labelled_by", "msr2604"), "status": "draft", "evidence": spec["evidence"],
                   **({"decoy": spec["decoy"]} if spec.get("decoy") else {})},
    }
    if spec.get("needs_context"):
        task["needs_context"] = True
    pack = load_packs()[spec["framework"]]
    task["_file"], task["_line"], task["_pack"] = str(pack.tasks_file), 0, pack.id
    problems = validate_task(task, pack)
    for k in ("_file", "_line", "_pack"):
        task.pop(k)
    lines = new_file_lines(diff)
    report = [f"{spec['id']}: {len(lines(diff))} diff lines"]
    for kind, items in (("defect", spec.get("defects", [])), ("also_valid", spec.get("also_valid", []))):
        for d in items:
            spots = [(d["file"], d["line"], kind), *((d["file"], a, "alt") for a in d.get("alt_lines", []))]
            spots += [(loc["file"], loc["line"], "alt-file") for loc in d.get("alt_locations", [])]
            for path, n, label in spots:
                code = lines.get((path, n))
                if code is None:
                    problems.append(f"{label} line {n} is not a context or added line of {path} in the diff")
                report.append(f"  {label:<10} {n:>5} | {(code or '??').strip()[:110]}")
    if problems:
        raise ValueError("; ".join(problems))
    return task, report


def append(task: dict, out: Path) -> None:
    existing = out.read_text(encoding="utf-8") if out.exists() else ""
    if any(line.strip() and json.loads(line).get("id") == task["id"] for line in existing.split("\n")):
        raise ValueError(f"{task['id']} already in {out}")
    if existing and not existing.endswith("\n"):
        existing += "\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(existing + json.dumps(task, ensure_ascii=False) + "\n", encoding="utf-8")
