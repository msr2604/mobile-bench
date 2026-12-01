"""Onboarding: doctor (is everything ready?), init (write settings), quickstart (first results in minutes)."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path

from review_bench.core import config
from review_bench.core.paths import ROOT, packs_dir
from review_bench.core.tasks import load_tasks, validate_all

KEY_ROUTES = [  # (env var, example model)
    ("ANTHROPIC_API_KEY", "anthropic/claude-sonnet-5-5"),
    ("OPENAI_API_KEY", "openai/<model>"),
    ("GOOGLE_API_KEY", "google/<model>"),
    ("OPENROUTER_API_KEY", "openrouter/<provider>/<model>"),
]


def model_routes() -> list[tuple[str, str]]:
    """(how, example model) for every way this machine can reach a model. Never reads key values."""
    routes = []
    if shutil.which(os.environ.get("CLAUDE_BIN", "claude")):
        routes.append(("Claude Code CLI login (no API key)", "claudecode/sonnet"))
    routes += [(f"{var} is set", example) for var, example in KEY_ROUTES if os.environ.get(var)]
    return routes


def doctor() -> list[tuple[bool, str, str]]:
    """(ok, check, how to fix)."""
    checks = []
    checks.append((sys.version_info >= (3, 11), f"Python {sys.version_info.major}.{sys.version_info.minor} (3.11+ needed)",
                   "install Python 3.11 or newer"))
    try:
        tasks, problems = validate_all()
        checks.append((not problems and bool(tasks), f"{len(tasks)} tasks in {packs_dir()} valid",
                       "run `review-bench validate` to see problems"))
    except Exception as exc:  # noqa: BLE001 - doctor reports, never crashes
        checks.append((False, f"packs could not be read: {exc}", "run from the repository folder, or set REVIEW_BENCH_PACKS"))
    has_inspect = importlib.util.find_spec("inspect_ai") is not None
    checks.append((has_inspect, "Inspect AI installed (needed to run models)", "pip install -e .  (inside a virtualenv)"))
    routes = model_routes()
    checks.append((bool(routes), "a way to reach a model: " + ("; ".join(f"{how} -> {ex}" for how, ex in routes) or "none found"),
                   "log in to the Claude Code CLI, or set an API key such as OPENROUTER_API_KEY (one key, many models)"))
    cfg = config.load()
    model = cfg["defaults"]["model"]
    checks.append((bool(model), f"default model in settings: {model or 'not set'}", "run `review-bench init`"))
    checks.append((shutil.which("git") is not None, "git available (mining tasks, repo mode)", "install git"))
    clones = sorted({t["source"]["repo"].split("/")[-1] for t in load_tasks() if t["origin"] == "mined"})
    have = [c for c in clones if (ROOT / "work" / c).exists()]
    checks.append((True, f"source repos cloned in work/: {len(have)} of {len(clones)} (only needed for --context repo and ai-check)",
                   "git clone --filter=blob:none <repo> work/<name>"))
    return checks


def init(answers: dict | None = None, interactive: bool = True, path: Path | None = None) -> Path:
    """Write settings. answers overrides prompts (used by tests and --yes)."""
    cfg = config.load()
    answers = answers or {}
    routes = model_routes()
    suggested = answers.get("model") or cfg["defaults"]["model"] or (routes[0][1] if routes else "")

    def ask(question: str, default: str) -> str:
        if not interactive:
            return default
        reply = input(f"{question} [{default}]: ").strip()
        return reply or default

    cfg["defaults"]["model"] = answers.get("model") or ask("Model to review with", suggested)
    # The judge decides whether alarms are real; a weak judge adds noise to everyone's shared signal,
    # so suggest the strongest model this machine can reach.
    strongest = "claudecode/fable" if any(ex.startswith("claudecode/") for _, ex in routes) else cfg["defaults"]["model"]
    judge = answers.get("judge_model", cfg["loop"]["judge_model"] or strongest)
    cfg["loop"]["judge_model"] = ask("Model that judges alarms on clean PRs (empty = never)", judge)
    cfg["loop"]["auto_judge"] = bool(cfg["loop"]["judge_model"]) and answers.get("auto_judge", True)
    cfg["community"]["share"] = answers.get("share") or ask("Suggest sharing results and lessons after runs? (ask/off)",
                                                            cfg["community"]["share"])
    return config.save(cfg, path or config.project_path())


def quickstart_ids(per_pack: int = 1, clean: int = 2) -> list[str]:
    """A small, fast, representative set: one real bug per pack plus a few clean PRs."""
    ids, seen = [], {}
    for t in load_tasks(split="test", context="diff"):
        if t["expected"].get("clean"):
            if sum(1 for i in ids if "-clean-" in i) < clean:
                ids.append(t["id"])
        elif t["origin"] == "mined" and seen.get(t["_pack"], 0) < per_pack:
            ids.append(t["id"])
            seen[t["_pack"]] = seen.get(t["_pack"], 0) + 1
    return ids
