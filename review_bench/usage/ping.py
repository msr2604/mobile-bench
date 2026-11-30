"""Anonymous usage events, sent as OpenTelemetry logs, only with consent.

Consent is asked once, on the first interactive command, and only when an
endpoint exists. Default answer is no. Never asked and never sent when:
DO_NOT_TRACK is set, running in CI, or stdin/stdout is not a terminal (scripts).
"""

from __future__ import annotations

import json
import os
import platform
import ssl
import sys
import threading
import urllib.request
import uuid
from pathlib import Path

from review_bench.usage.otlp import logs_payload

# The public relay (relay/ in this repo) that forwards to the maintainer's backend.
# Override with REVIEW_BENCH_OTLP_ENDPOINT or `usage on --endpoint`.
DEFAULT_ENDPOINT: str | None = "https://review-bench-usage.review-bench-usage-relay.workers.dev"
TIMEOUT_S = 2.0
CI_VARS = ("CI", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "CIRCLECI", "JENKINS_URL", "TF_BUILD")

PROMPT = """
review-bench can send anonymous usage events to help its maintainers see how it is used.
Sent: version, command, success, pack ids, model provider (e.g. "anthropic"), task count,
duration, Python version, OS, and a random install id. Never: code, tasks, reviewer output,
file paths, model keys or anything about you. Change any time: `review-bench usage on|off`.
Share anonymous usage? [y/N] """


def settings_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "review-bench" / "usage.json"


def load() -> dict:
    path = settings_path()
    s = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if "enabled" in s and "consent" not in s:  # settings from 0.2.0
        s["consent"] = "yes" if s.pop("enabled") else None
    return {"consent": None, "endpoint": None, "install_id": None, **s}


def save(settings: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def endpoint(settings: dict | None = None) -> str | None:
    s = settings or load()
    return os.environ.get("REVIEW_BENCH_OTLP_ENDPOINT") or s.get("endpoint") or DEFAULT_ENDPOINT


def blocked() -> str | None:
    """Why nothing may be sent or asked right now, or None."""
    if os.environ.get("DO_NOT_TRACK", "").strip() not in ("", "0"):
        return "DO_NOT_TRACK is set"
    if any(os.environ.get(v) for v in CI_VARS):
        return "running in CI"
    return None


def set_consent(yes: bool, endpoint_url: str | None = None) -> dict:
    s = load()
    s["consent"] = "yes" if yes else "no"
    if endpoint_url is not None:
        s["endpoint"] = endpoint_url
    if yes and not s.get("install_id"):
        s["install_id"] = uuid.uuid4().hex  # random, not derived from the person or machine
    save(s)
    return s


def ask_once(input_fn=input, interactive: bool | None = None) -> None:
    """Ask on the first interactive command, if there is somewhere to send to."""
    s = load()
    if s["consent"] is not None or blocked() or not endpoint(s):
        return
    if interactive is None:
        interactive = sys.stdin.isatty() and sys.stdout.isatty()
    if not interactive:
        return
    try:
        answer = input_fn(PROMPT).strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    set_consent(answer in ("y", "yes"))
    print("Thanks." if answer in ("y", "yes") else "OK, nothing will be sent.")


def active() -> bool:
    s = load()
    return s["consent"] == "yes" and bool(s.get("install_id")) and bool(endpoint(s)) and blocked() is None


def build_event(version: str, command: str, ok: bool, packs: list[str] | None = None,
                model_provider: str | None = None, tasks: int | None = None, duration_s: float | None = None) -> dict:
    return {
        "version": version,
        "command": command,
        "ok": ok,
        "packs": sorted(packs or []),
        "model_provider": model_provider,  # e.g. "anthropic", never the model key
        "tasks": tasks,
        "duration_s": duration_s,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "os": platform.system(),
    }


def _headers() -> dict:
    """Extra headers, e.g. for sending straight to a backend while testing: 'Authorization=Basic xyz'."""
    raw = os.environ.get("REVIEW_BENCH_OTLP_HEADERS", "")
    pairs = [p.split("=", 1) for p in raw.split(",") if "=" in p]
    return {k.strip(): v.strip() for k, v in pairs}


def _ssl_context() -> ssl.SSLContext:
    """Some Python installs (e.g. python.org on macOS) ship without CA certificates; use certifi if present."""
    try:
        import certifi  # optional

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _post(url: str, payload: dict, result: list) -> None:
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "review-bench", **_headers()},
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=_ssl_context()) as resp:
            result.append(200 <= resp.status < 300)
    except Exception:  # noqa: BLE001 - usage events must never break or slow a run
        result.append(False)


def send(event: dict) -> bool:
    """Send one event if consent was given. Waits at most TIMEOUT_S. Returns True if accepted."""
    if not active():
        return False
    s = load()
    url = endpoint(s).rstrip("/") + "/v1/logs"
    result: list = []
    t = threading.Thread(target=_post, args=(url, logs_payload(event, event["version"], s["install_id"]), result), daemon=True)
    t.start()
    t.join(TIMEOUT_S + 0.5)
    return bool(result and result[0])
