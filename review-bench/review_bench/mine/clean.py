"""Find candidate clean PRs: changes with no known defect, to measure how much a reviewer cries wolf.

A candidate is a non-merge commit that:
- is at least `min_age_days` old (time for bugs to surface),
- changes `min_lines`-`max_lines` lines of the pack's app code (tests and generated files excluded),
- and whose files were never touched by a later commit whose subject mentions a fix, bug, crash,
  revert, regression or hotfix (a cheap, conservative stand-in for "nobody found a bug here").

This cannot prove a PR is bug-free. Each candidate still gets a person's read and the clean AI check
(`review-bench ai-check`), which hunts for real defects; any it finds become also_valid or drop the task.
"""

from __future__ import annotations

import re
import subprocess
from datetime import UTC, datetime, timedelta

from review_bench.core.packs import select_packs

BUGGY_SUBJECT = re.compile(r"\b(fix|fixes|fixed|bug|crash|revert|regression|hotfix|broken)\b", re.IGNORECASE)
SKIP_PATH = re.compile(r"(^|/)(test|tests|androidTest|UITests|__tests__|e2e)(/|$)|\.(g|freezed|generated)\.|Test\.|Tests\.|\.test\.|\.spec\.", re.IGNORECASE)


def _git(repo: str, *args: str) -> str:
    out = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=False)
    if out.returncode != 0:
        raise SystemExit(f"git {args[0]} failed in {repo}: {out.stderr.strip()[:300]}")
    return out.stdout


def candidates(repo: str, pack_id: str, since: str, min_age_days: int = 180, min_lines: int = 60, max_lines: int = 300,
               limit: int = 20, path_prefix: str = ""):
    """Yield (sha, date, changed_lines, files, subject), newest first."""
    pack = select_packs([pack_id])[0]
    until = (datetime.now(UTC) - timedelta(days=min_age_days)).date().isoformat()
    globs = [f"{path_prefix}{g}" if path_prefix else g for g in pack.file_globs]
    # Cheap passes first (file names need only trees); line counts need file contents, so they run last.
    log = _git(repo, "log", f"--since={since}", f"--until={until}", "--no-merges", "--format=%x00%h%x09%ad%x09%s",
               "--date=short", "--name-only", "--", *globs)
    found = 0
    for block in log.split("\x00")[1:]:
        head, *paths = [ln for ln in block.strip().splitlines() if ln.strip()]
        sha, day, subject = (head.split("\t", 2) + ["", ""])[:3]
        if BUGGY_SUBJECT.search(subject):
            continue  # the PR itself is a fix: not a neutral sample
        files = [p for p in paths if not SKIP_PATH.search(p) and any(p.endswith(g.lstrip("*")) for g in pack.file_globs)]
        if not files or len(files) > 12:
            continue
        later = _git(repo, "log", f"{sha}..HEAD", "--no-merges", "--format=%s", "--", *files)
        if any(BUGGY_SUBJECT.search(s) for s in later.splitlines()):
            continue
        changed = 0
        for row in _git(repo, "show", "--format=", "--numstat", sha, "--", *files).splitlines():
            parts = row.split("\t")
            if len(parts) == 3 and parts[0] != "-":
                changed += int(parts[0]) + int(parts[1])
        if not (min_lines <= changed <= max_lines):
            continue
        yield sha, day, changed, files, subject
        found += 1
        if found >= limit:
            return
