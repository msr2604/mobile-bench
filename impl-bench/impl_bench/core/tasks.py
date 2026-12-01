"""Load and validate tasks. One JSONL file per framework in tasks/; one task per line."""

from __future__ import annotations

import json
import re
from pathlib import Path

from impl_bench.core import paths, toolchains

# framework -> platforms its tests may run on. "host" = the developer machine with no device or
# platform build (Jest, `flutter test`, plain Node or JVM tests).
FRAMEWORKS = {
    "compose": {"android"},
    "android_views": {"android"},
    "swiftui": {"ios"},
    "uikit": {"ios"},
    "flutter": {"android", "ios", "host"},
    "react_native": {"android", "ios", "host"},
    "demo": {"host"},
}
LABELS = {"compose": "Jetpack Compose", "android_views": "Android Views", "swiftui": "SwiftUI", "uikit": "UIKit",
          "flutter": "Flutter", "react_native": "React Native", "demo": "demo"}
SPLITS = {"dev", "test", "heldout", "demo"}
KINDS = {"bug_fix", "feature", "refactor"}
REQUIRED = ("id", "framework", "kind", "split", "source", "input", "env", "expected", "labels")
ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SHA = re.compile(r"^[0-9a-f]{7,40}$")
DEMO_REPO = "demo:"  # source.repo prefix for tasks built from demo/<name>/ instead of a GitHub repo


def platforms(task: dict) -> list[str]:
    return list(task["env"]["commands"])


def load_tasks(framework: str | None = None, split: str | None = None, ids: list[str] | None = None,
               tasks_dir: Path | None = None) -> list[dict]:
    """Tasks in file order. split None = every split except demo; "all" = every split."""
    root = tasks_dir or paths.TASKS_DIR
    files = [root / f"{framework}.jsonl"] if framework else sorted(root.glob("*.jsonl"))
    out = []
    for path in files:
        if not path.exists():
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            task = json.loads(line)
            task["_file"], task["_line"] = path.name, line_no
            if ids is not None and task.get("id") not in ids:
                continue
            if split is None and task.get("split") == "demo" and ids is None:
                continue
            if split not in (None, "all") and task.get("split") != split:
                continue
            out.append(task)
    return out


def validate(task: dict, known_toolchains: set[str] | None = None) -> list[str]:
    problems = [f"missing '{k}'" for k in REQUIRED if k not in task]
    if problems:
        return problems
    if not ID.match(str(task["id"])):
        problems.append("id must be lowercase letters, digits, '-' or '_'")
    fw = task["framework"]
    if fw not in FRAMEWORKS:
        return problems + [f"unknown framework '{fw}'"]
    if task.get("_file") and Path(task["_file"]).stem != fw:
        problems.append(f"task is in {task['_file']} but framework is '{fw}'")
    if task["kind"] not in KINDS:
        problems.append(f"unknown kind '{task['kind']}'")
    if task["split"] not in SPLITS:
        problems.append(f"unknown split '{task['split']}'")
    if (task["split"] == "demo") != (fw == "demo"):
        problems.append("the demo split is only for demo tasks, and demo tasks only for it")

    src = task["source"]
    for key in ("repo", "license", "base_commit", "gold_commit"):
        if not src.get(key):
            problems.append(f"source.{key} is required")
    if not str(src.get("repo", "")).startswith(DEMO_REPO):
        for key in ("base_commit", "gold_commit"):
            if src.get(key) and not SHA.match(src[key]):
                problems.append(f"source.{key} is not a commit sha")
    if not str(task["input"].get("problem_statement", "")).strip():
        problems.append("input.problem_statement is required")

    env = task["env"]
    if known_toolchains is not None and env.get("toolchain") not in known_toolchains:
        problems.append(f"unknown toolchain '{env.get('toolchain')}'")
    cmds = env.get("commands") or {}
    if not cmds:
        problems.append("env.commands needs at least one platform")
    for platform, c in cmds.items():
        if platform not in FRAMEWORKS[fw]:
            problems.append(f"platform '{platform}' is not valid for {fw}")
        if not isinstance(c, dict) or not c.get("test"):
            problems.append(f"env.commands.{platform} needs a test command")
        elif task["expected"].get("pass_to_pass") and not c.get("report"):
            problems.append(f"env.commands.{platform} needs a JUnit report when there are pass_to_pass tests "
                            "(without one every test shares the test command's exit code)")

    exp = task["expected"]
    if not exp.get("fail_to_pass"):
        problems.append("expected.fail_to_pass is empty")
    if not exp.get("test_files"):
        problems.append("expected.test_files is empty (the files that hold the hidden tests)")
    overlap = set(exp.get("fail_to_pass", [])) & set(exp.get("pass_to_pass", []))
    if overlap:
        problems.append(f"tests in both fail_to_pass and pass_to_pass: {sorted(overlap)}")

    verified = set(task["labels"].get("verified_on", []))
    if task["split"] in {"test", "heldout"} and verified != set(cmds):
        problems.append("test and heldout tasks must be verified on every platform they list")
    return problems


def validate_all(tasks_dir: Path | None = None) -> tuple[list[dict], list[str]]:
    """Every task in every split, with a list of problems (file:line [id] problem)."""
    known = toolchains.names()
    tasks, problems, seen = [], [], set()
    root = tasks_dir or paths.TASKS_DIR
    for path in sorted(root.glob("*.jsonl")):
        for t in load_tasks(framework=path.stem, split="all", tasks_dir=root):
            found = validate(t, known)
            if t.get("id") in seen:
                found.append(f"duplicate id '{t.get('id')}'")
            seen.add(t.get("id"))
            problems += [f"tasks/{t['_file']}:{t['_line']} [{t.get('id')}] {p}" for p in found]
            tasks.append(t)
    return tasks, problems


def rewrite(task_id: str, update) -> bool:
    """Apply update(task) to one task in place in its file. Returns True if found."""
    for path in sorted(paths.TASKS_DIR.glob("*.jsonl")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if line.strip() and json.loads(line).get("id") == task_id:
                task = json.loads(line)
                update(task)
                lines[i] = json.dumps(task, ensure_ascii=False)
                path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                return True
    return False
