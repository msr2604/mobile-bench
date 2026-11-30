"""Opt-in usage pings."""

from __future__ import annotations

import json
import os
import platform
import sys
import urllib.request
import uuid
from pathlib import Path


def settings_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "review-bench" / "usage.json"


def load() -> dict:
    path = settings_path()
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"enabled": False, "endpoint": None, "install_id": None}


def save(settings: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def set_enabled(enabled: bool, endpoint: str | None = None) -> dict:
    s = load()
    s["enabled"] = enabled
    if endpoint is not None:
        s["endpoint"] = endpoint
    if enabled and not s.get("install_id"):
        s["install_id"] = uuid.uuid4().hex  # random, not tied to the person or machine
    save(s)
    return s


def active() -> bool:
    if os.environ.get("DO_NOT_TRACK", "").strip() not in ("", "0"):
        return False
    s = load()
    return bool(s.get("enabled") and s.get("endpoint"))


def build_event(version: str, command: str, ok: bool, packs: list[str] | None = None,
                model_provider: str | None = None, tasks: int | None = None, duration_s: float | None = None) -> dict:
    return {
        "v": 1,
        "install_id": load().get("install_id"),
        "version": version,
        "command": command,
        "ok": ok,
        "packs": sorted(packs or []),
        "model_provider": model_provider,  # e.g. "anthropic", never the API key
        "tasks": tasks,
        "duration_s": duration_s,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "os": platform.system(),
    }


def send(event: dict) -> bool:
    if not active():
        return False
    try:
        req = urllib.request.Request(
            load()["endpoint"], data=json.dumps(event).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "review-bench"}, method="POST",
        )
        urllib.request.urlopen(req, timeout=2).close()
        return True
    except Exception:  # noqa: BLE001 - usage pings must never break a run
        return False
