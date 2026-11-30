"""Repo-context review: give the reviewer a read-only copy of the app's code at the PR commit.

The snapshot is `git archive` of the PR commit (no .git folder, so no history and no later fixes),
limited to the top-level folders the PR touches, cached under work/.snapshots/.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from review_bench.core.diffs import changed_files
from review_bench.core.paths import ROOT

CONTEXT_NOTE = (
    "\n\nThe repository at this PR's head commit is in your current directory (read-only; no git history). "
    "Read any files you need to judge the change: callers, contracts, threading, lifecycle. "
    "Report findings only for lines of this diff, using the file paths and new-file line numbers shown in the diff."
)


def work_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_WORK", ROOT / "work"))


def snapshot(task: dict) -> Path:
    src = task["source"]
    if task.get("origin") != "mined":
        raise ValueError(f"{task['id']}: repo context needs a mined task (seeded tasks have no repository)")
    repo = work_dir() / src["repo"].split("/")[-1]
    if not repo.exists():
        raise FileNotFoundError(f"{task['id']}: clone {src['repo']} into {repo} first")
    out = work_dir() / ".snapshots" / f"{repo.name}-{src['pr_commit']}"
    if (out / ".complete").exists():
        return out
    tops = sorted({path.split("/")[0] for path in changed_files(task["input"]["diff"])})
    tops = [t for t in tops if "." not in t] or tops  # a top-level folder, not a single root file
    out.mkdir(parents=True, exist_ok=True)
    archive = subprocess.Popen(["git", "-C", str(repo), "archive", "--format=tar", src["pr_commit"], *tops], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(out)], stdin=archive.stdout, check=True)
    if archive.wait() != 0:
        raise RuntimeError(f"{task['id']}: git archive failed")
    (out / ".complete").write_text("ok")
    return out
