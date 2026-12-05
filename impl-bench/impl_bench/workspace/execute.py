"""Run a task's setup, build and test commands on one platform, and read the test outcomes."""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from pathlib import Path

from impl_bench.core import results, scoring

STEP_TIMEOUT_S = 3600


def _run(cmd: str, cwd: Path, log, timeout: int) -> int | None:
    """Exit code, or None on timeout. Output goes to the log file.

    The command gets its own process group, so a timeout stops everything it started, not only the shell.
    """
    log.write(f"\n$ {cmd}\n")
    log.flush()
    proc = subprocess.Popen(cmd, shell=True, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        log.write(f"\n[timed out after {timeout}s]\n")
        return None
    finally:
        if proc.poll() is None:  # timed out, or the harness itself was interrupted
            try:
                os.killpg(proc.pid, 9)
            except (ProcessLookupError, PermissionError):
                proc.kill()
            proc.wait()


def run_platform(checkout: Path, task: dict, platform: str, test_ids: list[str], log_path: Path,
                 timeout: int = STEP_TIMEOUT_S) -> tuple[str, dict[str, bool | None], float]:
    """(status, outcome per test id, seconds). status: ok, setup_failed, build_failed, test_timeout.

    `{tests}` in the test command is replaced by the test ids. With a `report` glob the outcome of each test comes
    from JUnit XML; without one, every test shares the test command's exit code.
    """
    cmds = task["env"]["commands"][platform]
    cwd = checkout / task["source"].get("app_dir", "")
    start = time.monotonic()
    report = cmds.get("report")
    if report:
        for old in cwd.glob(report):
            old.unlink(missing_ok=True)
    with log_path.open("w", encoding="utf-8", errors="replace") as log:
        for step, status in (("setup", "setup_failed"), ("build", "build_failed")):
            if cmds.get(step) and _run(cmds[step], cwd, log, timeout) != 0:
                return status, dict.fromkeys(test_ids), time.monotonic() - start
        cmd = cmds["test"].replace("{tests}", " ".join(shlex.quote(t) for t in test_ids))
        code = _run(cmd, cwd, log, timeout)
    seconds = time.monotonic() - start
    if code is None:
        return "test_timeout", dict.fromkeys(test_ids), seconds
    if report:
        cases = results.collect(cwd, report)
        return scoring.OK, {t: results.outcome(t, cases) for t in test_ids}, seconds
    return scoring.OK, dict.fromkeys(test_ids, code == 0), seconds
