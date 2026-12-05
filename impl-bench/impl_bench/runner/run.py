"""Run an agent on tasks: give it a clean checkout, collect its patch, run the hidden tests, write a run card."""

from __future__ import annotations

import platform as _platform
import secrets
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from impl_bench.agents import cli as agents
from impl_bench.core import __version__, paths, prompt, runcard, scoring, toolchains
from impl_bench.core.tasks import platforms as task_platforms
from impl_bench.workspace import execute, git


def plan(tasks: list[dict], only: list[str] | None = None) -> tuple[list[tuple[dict, list[str]]], list[dict]]:
    """Which platforms of each task this machine can run. Returns (runnable, skipped with reasons)."""
    runnable, skipped = [], []
    for t in tasks:
        chosen = []
        for p in task_platforms(t):
            if only and p not in only:
                continue
            gaps = toolchains.missing(t["env"]["toolchain"], p)
            if gaps:
                skipped.append({"task": t["id"], "platform": p, "missing": gaps})
            else:
                chosen.append(p)
        if chosen:
            runnable.append((t, chosen))
    return runnable, skipped


def attempt(task: dict, platforms: list[str], agent: agents.Agent, out: Path, keep: bool = False) -> dict:
    """One attempt at one task. Everything it produced is kept in `out`."""
    out.mkdir(parents=True, exist_ok=True)
    src = task["source"]
    repo = fetch(task)
    # The agent can see this path. A task id can carry words from the fix's title, so the name is random.
    scratch = Path(tempfile.mkdtemp(prefix="impl-bench-", dir=_scratch_root()))
    try:
        work = scratch / "agent"
        git.export(repo, src["base_commit"], work)
        start_commit = git.snapshot(work)
        try:  # the prompt file and the log stay in the scratch folder while the agent runs, for the same reason
            result = agents.run(agent, prompt.build(task), work, scratch / "agent.log")
        finally:
            for name in ("prompt.md", "agent.log"):
                if (scratch / name).exists():
                    shutil.copy(scratch / name, out / name)
        patch = git.patch_since(work, start_commit)
        (out / "patch.diff").write_bytes(patch)
        error = agents.failure(result)
        if error:  # the agent tool broke: nothing to score, and not a failed attempt either
            (out / "error.txt").write_text(error + "\n", encoding="utf-8")
            verdicts = {p: scoring.platform_verdict("error", {}, {}) for p in platforms}
        else:
            verdicts = _score(task, platforms, repo, patch, scratch / "check", out)
    finally:
        if keep:
            print(f"kept checkouts in {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)
    return {
        "task": task["id"],
        "framework": task["framework"],
        "resolved": scoring.attempt_resolved(verdicts),
        **({"error": error} if error else {}),
        "platforms": verdicts,
        "patch_bytes": len(patch),
        "agent": {"exit_code": result.exit_code, "seconds": round(result.seconds, 1), "timed_out": result.timed_out,
                  **result.details},
    }


def _score(task: dict, platforms: list[str], repo: Path, patch: bytes, check: Path, out: Path) -> dict[str, dict]:
    """Apply the patch to a clean checkout, put the hidden tests in, and run them on each platform."""
    src = task["source"]
    git.export(repo, src["base_commit"], check)
    error = git.apply_patch(check, patch)
    if error:
        (out / "apply-error.txt").write_text(error, encoding="utf-8")
        return {p: scoring.platform_verdict("patch_failed", {}, {}) for p in platforms}
    git.copy_files_from(repo, src["gold_commit"], task["expected"]["test_files"], check)
    f2p, p2p = task["expected"]["fail_to_pass"], task["expected"].get("pass_to_pass", [])
    verdicts = {}
    for p in platforms:
        status, outcome, seconds = execute.run_platform(check, task, p, f2p + p2p, out / f"test-{p}.log")
        verdicts[p] = scoring.platform_verdict(status, {t: outcome[t] for t in f2p}, {t: outcome[t] for t in p2p})
        verdicts[p]["seconds"] = round(seconds, 1)
    return verdicts


def fetch(task: dict) -> Path:
    """The task's repository with its base and fix commits present."""
    src = task["source"]
    repo = git.clone(src["repo"])
    for commit in (src["base_commit"], src["gold_commit"]):
        git.ensure_commit(repo, commit)
    return repo


def _scratch_root() -> Path:
    """Agent checkouts live in the system temporary folder, apart from the cache that holds the source clones."""
    return Path(tempfile.gettempdir())


def run(tasks: list[dict], agent: agents.Agent, attempts: int = 1, jobs: int = 1, only: list[str] | None = None,
        selection: dict | None = None, keep: bool = False, progress=print) -> tuple[dict, Path]:
    runnable, skipped = plan(tasks, only)
    if not runnable:
        raise SystemExit("Nothing this machine can run. `impl-bench doctor` shows which toolchains are missing.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{stamp}-{agent.label.replace('/', '_')}-{secrets.token_hex(2)}"
    root = paths.runs_dir() / run_id
    work = [(t, ps, n) for t, ps in runnable for n in range(1, attempts + 1)]

    def one(item):
        t, ps, n = item
        out = root / t["id"] / str(n)
        try:
            a = attempt(t, ps, agent, out, keep)
        except Exception as exc:  # noqa: BLE001 - one broken attempt must not lose the whole run
            out.mkdir(parents=True, exist_ok=True)
            (out / "error.txt").write_text(f"{type(exc).__name__}: {exc}\n", encoding="utf-8")
            a = {"task": t["id"], "framework": t["framework"], "resolved": False, "error": f"{type(exc).__name__}: {exc}"[:500],
                 "platforms": {p: scoring.platform_verdict("error", {}, {}) for p in ps}, "patch_bytes": 0, "agent": {}}
        a["attempt"] = n
        mark = "resolved" if a["resolved"] else f"error: {a['error']}" if a.get("error") else ", ".join(f"{p}: {v['status']}" if v["status"] != scoring.OK
                                                          else f"{p}: tests failed" for p, v in a["platforms"].items())
        progress(f"  {t['id']} #{n}: {mark}")
        return a

    for t, _ in runnable:  # clone and fetch once, before attempts run in parallel
        fetch(t)
    started = time.monotonic()
    progress(f"Running {agent.label} on {len(runnable)} tasks x {attempts} attempts ({jobs} at a time)...")
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        results = list(pool.map(one, work))
    card = {
        "bench": "impl-bench",
        "bench_version": __version__,
        "run_id": run_id,
        "created": stamp,
        "agent": {"kind": agent.kind, "model": agent.model, "shell": agent.shell,
                  "command": agent.command or None, "tested_adapter": agent.kind in agents.TESTED},
        "selection": selection or {},
        "attempts_per_task": attempts,
        "machine": {"os": _platform.system(), "arch": _platform.machine()},
        "skipped": skipped,
        "partial": bool(skipped),
        "seconds": round(time.monotonic() - started, 1),
        "results": results,
        "totals": runcard.totals(results),
    }
    return card, runcard.save(card)
