"""Repo-context review: give the reviewer a read-only copy of the app's code at the PR commit.

The snapshot is `git archive` of the PR commit (no .git folder, so no history and no later fixes),
limited to the top-level folders the PR touches plus the files at the repository root (build and
package files). Snapshots are cached outside this repository, in ~/.cache/review-bench/snapshots
or $REVIEW_BENCH_SNAPSHOTS, so the reviewer never runs inside a folder that holds answer keys.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from review_bench.core.diffs import changed_files
from review_bench.core.paths import work_dir

CONTEXT_NOTE = (
    "\n\nThe repository at this PR's head commit is in your current directory (read-only; no git history). "
    "Read any files you need to judge the change: callers, contracts, threading, lifecycle. "
    "Report findings only for lines of this diff, using the file paths and new-file line numbers shown in the diff."
)


def snapshots_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_SNAPSHOTS") or Path.home() / ".cache" / "review-bench" / "snapshots")


def snapshot(task: dict) -> Path:
    src = task["source"]
    if task.get("origin") != "mined":
        raise ValueError(f"{task['id']}: repo context needs a mined task (seeded tasks have no repository)")
    repo = work_dir() / src["repo"].split("/")[-1]
    if not repo.exists():
        raise FileNotFoundError(f"{task['id']}: clone {src['repo']} into {repo} first")
    out = snapshots_dir() / f"{repo.name}-{src['pr_commit']}"
    if (out / ".complete").exists():
        return out
    tree = subprocess.run(["git", "-C", str(repo), "ls-tree", src["pr_commit"]],
                          capture_output=True, text=True, check=True).stdout.splitlines()
    root_files = {line.split("\t", 1)[1] for line in tree if line.split()[1:2] == ["blob"]}
    tops = {path.split("/")[0] for path in changed_files(task["input"]["diff"])} | root_files
    shutil.rmtree(out, ignore_errors=True)  # a half-written snapshot from an earlier failure
    out.mkdir(parents=True)
    try:
        archive = subprocess.Popen(["git", "-C", str(repo), "archive", "--format=tar", src["pr_commit"], *sorted(tops)],
                                   stdout=subprocess.PIPE)
        try:
            subprocess.run(["tar", "-x", "-C", str(out)], stdin=archive.stdout, check=True)
        finally:
            archive.stdout.close()
        if archive.wait() != 0:
            raise RuntimeError(f"{task['id']}: git archive failed")
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    (out / ".complete").write_text("ok")
    return out
