"""Check that a task is real before it is accepted, on one platform.

1. Fix:  the fix commit, all fail_to_pass and pass_to_pass tests pass, the same way on every repeat (no flakes).
2. Base: the base commit with the hidden test files copied in; no fail_to_pass test passes. If the base builds,
         every pass_to_pass test must pass there too. A hidden test that does not compile at the base counts as
         failing (normal for Kotlin and Swift features: the test calls code that does not exist yet), and the fix
         commit building in the same environment shows the build tools work. A base whose setup fails or whose
         tests time out proves nothing and fails the check.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from impl_bench.core import paths, scoring
from impl_bench.workspace import execute, git


def verify(task: dict, platform: str, repeats: int = 3, log_dir: Path | None = None) -> dict:
    src, exp = task["source"], task["expected"]
    f2p, p2p = exp["fail_to_pass"], exp.get("pass_to_pass", [])
    repo = git.clone(src["repo"])
    for commit in (src["base_commit"], src["gold_commit"]):
        git.ensure_commit(repo, commit)
    logs = log_dir or paths.runs_dir() / "verify" / task["id"]
    logs.mkdir(parents=True, exist_ok=True)
    report: dict = {"task": task["id"], "platform": platform, "problems": []}

    changed = set(git.changed_files(repo, src["base_commit"], src["gold_commit"]))
    stray = [f for f in exp["test_files"] if f not in changed]
    if stray:
        report["problems"].append(f"test_files not changed by the fix: {stray}")

    scratch = Path(tempfile.mkdtemp(prefix=f"impl-bench-verify-{task['id']}-"))
    try:
        gold = scratch / "gold"
        git.export(repo, src["gold_commit"], gold)
        seen = []
        for n in range(1, repeats + 1):
            status, outcome, _ = execute.run_platform(gold, task, platform, f2p + p2p, logs / f"{platform}-fix-{n}.log")
            seen.append((status, outcome))
            if status != scoring.OK:
                report["problems"].append(f"fix commit: {status} (see {platform}-fix-{n}.log)")
                break
            failing = sorted(t for t, ok in outcome.items() if not ok)
            if failing:
                report["problems"].append(f"fix commit, run {n}: tests not passing: {failing}")
        if len({repr(s) for s in seen}) > 1:
            report["problems"].append("flaky: results differ between repeats at the fix commit")

        base = scratch / "base"
        git.export(repo, src["base_commit"], base)
        git.copy_files_from(repo, src["gold_commit"], exp["test_files"], base)
        status, outcome, _ = execute.run_platform(base, task, platform, f2p + p2p, logs / f"{platform}-base.log")
        report["base_status"] = status
        if status not in (scoring.OK, "build_failed"):
            report["problems"].append(f"base commit: {status}, so its test results prove nothing "
                                      f"(see {platform}-base.log)")
        passing = sorted(t for t in f2p if outcome.get(t))
        if passing:
            report["problems"].append(f"base commit: fail_to_pass tests already pass: {passing}")
        if status == scoring.OK:
            broken = sorted(t for t in p2p if not outcome.get(t))
            if broken:
                report["problems"].append(f"base commit: pass_to_pass tests not passing: {broken}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    report["verified"] = not report["problems"]
    report["logs"] = str(logs)
    return report
