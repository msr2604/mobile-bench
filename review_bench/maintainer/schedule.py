"""Run `maintainer collect` + `maintainer report` once a day, so GitHub's 14-day traffic window is never lost.

macOS: a LaunchAgent (runs at the set hour; if the Mac was asleep, launchd runs it at the next wake).
Linux and others: prints a crontab line to add with `crontab -e`.
"""

from __future__ import annotations

import os
import platform
import plistlib
import shlex
import subprocess
from pathlib import Path

from review_bench.maintainer import home

LABEL = "com.mobile-review-bench.maintainer"


def command(python: str, workdir: str) -> list[str]:
    script = f"cd {shlex.quote(workdir)} && {shlex.quote(python)} -m review_bench maintainer collect && " \
             f"{shlex.quote(python)} -m review_bench maintainer report >/dev/null"
    return ["/bin/sh", "-c", script]


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def install(python: str, workdir: str, hour: int = 9, gh_bin: str | None = None) -> str:
    log = home() / "collect.log"
    home().mkdir(parents=True, exist_ok=True)
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin", "MAINTAINER_HOME": str(home()), "DO_NOT_TRACK": "1"}
    if gh_bin:
        env["GH_BIN"] = gh_bin
    if platform.system() != "Darwin":
        line = f"0 {hour} * * * " + " ".join(shlex.quote(c) for c in command(python, workdir)) + f" >> {shlex.quote(str(log))} 2>&1"
        envs = " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items())
        return f"Add this line with `crontab -e`:\n{envs} {line}"
    data = {
        "Label": LABEL,
        "ProgramArguments": command(python, workdir),
        "StartCalendarInterval": {"Hour": hour, "Minute": 0},
        "EnvironmentVariables": env,
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
        "RunAtLoad": False,
    }
    path = plist_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", domain, str(path)], capture_output=True)  # replace an older version
    path.write_bytes(plistlib.dumps(data))
    out = subprocess.run(["launchctl", "bootstrap", domain, str(path)], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"launchctl bootstrap failed: {out.stderr.strip()}")
    return f"Scheduled daily at {hour:02d}:00 ({path}). Log: {log}"


def uninstall() -> str:
    path = plist_path()
    if platform.system() != "Darwin":
        return "Remove the review-bench line with `crontab -e`."
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(path)], capture_output=True)
    if path.exists():
        path.unlink()
        return f"Removed {path}"
    return "Nothing scheduled."


def status() -> str:
    if platform.system() != "Darwin":
        return "Check `crontab -l`."
    out = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"], capture_output=True, text=True)
    if out.returncode != 0:
        return "Not scheduled."
    state = next((ln.strip() for ln in out.stdout.splitlines() if ln.strip().startswith("state =")), "")
    runs = next((ln.strip() for ln in out.stdout.splitlines() if ln.strip().startswith("runs =")), "")
    return f"Scheduled ({plist_path()}). {state} {runs}".strip()
