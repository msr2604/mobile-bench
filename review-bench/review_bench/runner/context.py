"""Repo-context review: give the reviewer a read-only copy of the app's code at the PR commit.

The snapshot is `git archive` of the PR commit (no .git folder, so no history and no later fixes),
limited to the top-level folders the PR touches plus the files at the repository root (build and
package files). Files that coding agents load as instructions (CLAUDE.md, AGENTS.md, .claude/ and the
like) are removed, so the reviewed app cannot steer the reviewer. Snapshots are cached outside this repository, in ~/.cache/review-bench/snapshots
or $REVIEW_BENCH_SNAPSHOTS, so the reviewer never runs inside a folder that holds answer keys.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from review_bench.core.diffs import changed_files
from review_bench.core.paths import work_dir
from review_bench.core.tasks import git_ref

CONTEXT_NOTE = (
    "\n\nThe repository at this PR's head commit is in your current directory (read-only; no git history). "
    "Read any files you need to judge the change: callers, contracts, threading, lifecycle. "
    "Report findings only for lines of this diff, using the file paths and new-file line numbers shown in the diff."
)


def snapshots_dir() -> Path:
    return Path(os.environ.get("REVIEW_BENCH_SNAPSHOTS") or Path.home() / ".cache" / "review-bench" / "snapshots")


# Files that coding agents load as instructions. A reviewed app's own copy must not steer the reviewer.
AGENT_FILES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", ".mcp.json", ".cursorrules", "copilot-instructions.md"}
AGENT_DIRS = {".claude", ".cursor", ".gemini", ".codex"}
MARK = "2"  # snapshot layout version; older snapshots are cleaned when next used


def strip_agent_files(root: Path) -> None:
    for path in sorted(root.rglob("*"), reverse=True):
        if path.is_symlink() or not path.exists():
            continue
        if path.is_dir() and path.name in AGENT_DIRS:
            shutil.rmtree(path, ignore_errors=True)
        elif path.is_file() and path.name in AGENT_FILES:
            path.unlink()


def snapshot(task: dict) -> Path:
    src = task["source"]
    if task.get("origin") != "mined":
        raise ValueError(f"{task['id']}: repo context needs a mined task (seeded tasks have no repository)")
    commit = git_ref(task, "pr_commit")
    repo = work_dir() / src["repo"].split("/")[-1]
    if not repo.exists():
        raise FileNotFoundError(f"{task['id']}: clone {src['repo']} into {repo} first")
    out = snapshots_dir() / f"{repo.name}-{commit}"
    if out.resolve().parent != snapshots_dir().resolve():
        raise ValueError(f"{task['id']}: snapshot path leaves the snapshot folder")
    done = out / ".complete"
    if done.exists():
        if done.read_text() != MARK:
            strip_agent_files(out)
            done.write_text(MARK)
        return out
    tree = subprocess.run(["git", "-C", str(repo), "ls-tree", commit],
                          capture_output=True, text=True, check=True).stdout.splitlines()
    root_files = {line.split("\t", 1)[1] for line in tree if line.split()[1:2] == ["blob"]}
    tops = {path.split("/")[0] for path in changed_files(task["input"]["diff"])} | root_files
    tops = sorted(t if not t.startswith("-") else f"./{t}" for t in tops)  # never let a file name read as an option
    shutil.rmtree(out, ignore_errors=True)  # a half-written snapshot from an earlier failure
    out.mkdir(parents=True)
    try:
        archive = subprocess.Popen(["git", "-C", str(repo), "archive", "--format=tar", commit, *tops],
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
    strip_agent_files(out)
    done.write_text(MARK)
    return out
