"""Settings: `review-bench.toml` in the current folder, then ~/.config/review-bench/config.toml, then defaults.

`review-bench init` writes the file. Every value can still be overridden by a command-line flag.
"""

from __future__ import annotations

import json
import os
import tomllib
from copy import deepcopy
from pathlib import Path

DEFAULTS: dict = {
    "defaults": {
        "model": "",  # e.g. "claudecode/sonnet" or "openrouter/<provider>/<model>"
        "split": "dev",
        "repeats": 3,
        "context": "diff",
    },
    "loop": {
        "auto_learn": True,  # refresh proposed lessons after every run (free, no model calls)
        "judge_model": "",  # model that judges alarms on clean tasks; empty = do not judge
        "auto_judge": False,  # judge new clean-task alarms after every run (one model call per new spot)
        "trial_model": "",  # model used to try out proposed reviewer lessons; empty = the run's model
    },
    "community": {
        "upstream": "msr2604/mobile-review-bench",  # where shared results and lessons go (GitHub owner/name)
        "share": "ask",  # ask | off: whether `run` suggests sharing results
    },
}


def user_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "review-bench" / "config.toml"


def project_path() -> Path:
    return Path.cwd() / "review-bench.toml"


def _merge(base: dict, extra: dict) -> dict:
    out = deepcopy(base)
    for section, values in extra.items():
        if isinstance(values, dict) and isinstance(out.get(section), dict):
            out[section].update(values)
        else:
            out[section] = values
    return out


def load() -> dict:
    cfg = deepcopy(DEFAULTS)
    for path in (user_path(), project_path()):
        if path.exists():
            with path.open("rb") as f:
                cfg = _merge(cfg, tomllib.load(f))
    return cfg


def _toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return json.dumps(str(v))  # a JSON string is a valid TOML basic string, control characters included


def dumps(cfg: dict) -> str:
    lines = ["# review-bench settings. Flags on the command line override these.", ""]
    for section, values in cfg.items():
        lines.append(f"[{section}]")
        lines += [f"{k} = {_toml_value(v)}" for k, v in values.items()]
        lines.append("")
    return "\n".join(lines)


def save(cfg: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(cfg), encoding="utf-8")
    return path
