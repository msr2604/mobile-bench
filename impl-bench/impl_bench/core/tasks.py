"""Load and validate tasks. One JSONL file per framework in tasks/; one task per line."""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath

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
OBJECTS = ("source", "input", "env", "expected", "labels")
ID = re.compile(r"[a-z0-9][a-z0-9_-]*")  # also a folder name under runs/, so no slashes or dots
SHA = re.compile(r"[0-9a-f]{7,40}")
DEMO_REPO = "demo:"  # source.repo prefix for tasks built from demo/<name>/ instead of a GitHub repo
NOT_VERIFIED = "test and heldout tasks must be verified on every platform they list"


def platforms(task: dict) -> list[str]:
    return list(task["env"]["commands"])


def where(task: dict) -> str:
    """file:line [id], the start of every problem line."""
    return f"tasks/{task.get('_file')}:{task.get('_line')} [{task.get('id')}]"


def load_tasks(framework: str | None = None, split: str | None = None, ids: list[str] | None = None,
               tasks_dir: Path | None = None, problems: list[str] | None = None) -> list[dict]:
    """Tasks in file order. split None = every split except demo; "all" = every split.

    A line that is not a JSON object is added to `problems` and skipped; without that list it is a ValueError.
    """
    root = tasks_dir or paths.TASKS_DIR
    files = [root / f"{framework}.jsonl"] if framework else sorted(root.glob("*.jsonl"))
    out = []
    for path in files:
        if not path.exists():
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                task = json.loads(line)
                if not isinstance(task, dict):
                    raise ValueError("expected an object")
            except ValueError as exc:
                problem = f"tasks/{path.name}:{line_no} is not a JSON object: {exc}"
                if problems is None:
                    raise ValueError(problem) from None
                problems.append(problem)
                continue
            task["_file"], task["_line"] = path.name, line_no
            if ids is not None and task.get("id") not in ids:
                continue
            if split is None and task.get("split") == "demo" and ids is None:
                continue
            if split not in (None, "all") and task.get("split") != split:
                continue
            out.append(task)
    return out


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) and v for v in value)


def _path_problem(value, empty_ok: bool = False) -> str | None:
    """Paths in a task are joined to the checkout, so they must stay inside it."""
    if not isinstance(value, str):
        return "must be a string"
    if not value:
        return None if empty_ok else "is empty"
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        return "must be a relative path inside the repository, without '..'"
    if path.as_posix() != value:
        return "must be a plain path: no './', no doubled or trailing '/' (a file, not a folder)"
    return None


def validate(task: dict, known_toolchains: set[str] | None = None) -> list[str]:
    problems = [f"missing '{k}'" for k in REQUIRED if k not in task]
    problems += [f"'{k}' must be an object" for k in OBJECTS if k in task and not isinstance(task[k], dict)]
    if problems:
        return problems
    if not isinstance(task["id"], str) or not ID.fullmatch(task["id"]):
        problems.append("id must be lowercase letters, digits, '-' or '_'")
    fw = task["framework"]
    if not isinstance(fw, str) or fw not in FRAMEWORKS:
        return problems + [f"unknown framework '{fw}'"]
    if task.get("_file") and Path(task["_file"]).stem != fw:
        problems.append(f"task is in {task['_file']} but framework is '{fw}'")
    if not isinstance(task["kind"], str) or task["kind"] not in KINDS:
        problems.append(f"unknown kind '{task['kind']}'")
    if not isinstance(task["split"], str) or task["split"] not in SPLITS:
        problems.append(f"unknown split '{task['split']}'")
    if (task["split"] == "demo") != (fw == "demo"):
        problems.append("the demo split is only for demo tasks, and demo tasks only for it")

    src = task["source"]
    for key in ("repo", "license", "base_commit", "gold_commit"):
        if not src.get(key) or not isinstance(src[key], str):
            problems.append(f"source.{key} is required")
    if not str(src.get("repo", "")).startswith(DEMO_REPO):
        for key in ("base_commit", "gold_commit"):
            if isinstance(src.get(key), str) and src[key] and not SHA.fullmatch(src[key]):
                problems.append(f"source.{key} is not a commit sha")
    if "app_dir" in src and (problem := _path_problem(src["app_dir"], empty_ok=True)):
        problems.append(f"source.app_dir {problem}")
    statement = task["input"].get("problem_statement")
    if not isinstance(statement, str) or not statement.strip():
        problems.append("input.problem_statement is required")
    if not isinstance(task["input"].get("spec", ""), str):
        problems.append("input.spec must be a string")

    env = task["env"]
    if known_toolchains is not None and (not isinstance(env.get("toolchain"), str)
                                         or env["toolchain"] not in known_toolchains):
        problems.append(f"unknown toolchain '{env.get('toolchain')}'")
    cmds = env.get("commands") or {}
    if not isinstance(cmds, dict):
        problems.append("env.commands must be an object")
        cmds = {}
    elif not cmds:
        problems.append("env.commands needs at least one platform")

    exp = task["expected"]
    f2p, p2p, test_files = exp.get("fail_to_pass"), exp.get("pass_to_pass", []), exp.get("test_files")
    if not _strings(f2p) or not f2p:
        problems.append("expected.fail_to_pass must be a list of test ids, with at least one")
        f2p = []
    if not _strings(p2p):
        problems.append("expected.pass_to_pass must be a list of test ids")
        p2p = []
    if not isinstance(test_files, list) or not test_files:
        problems.append("expected.test_files must be a list of the files that hold the hidden tests, with at least one")
        test_files = []
    for f in test_files:
        if problem := _path_problem(f):
            problems.append(f"expected.test_files entry {f!r} {problem}")
    overlap = set(f2p) & set(p2p)
    if overlap:
        problems.append(f"tests in both fail_to_pass and pass_to_pass: {sorted(overlap)}")

    for platform, c in cmds.items():
        if platform not in FRAMEWORKS[fw]:
            problems.append(f"platform '{platform}' is not valid for {fw}")
        if not isinstance(c, dict) or not c.get("test"):
            problems.append(f"env.commands.{platform} needs a test command")
            continue
        for step in ("setup", "build", "test"):
            if not isinstance(c.get(step, ""), str):
                problems.append(f"env.commands.{platform}.{step} must be a string")
        if "report" in c and (problem := _path_problem(c["report"], empty_ok=True)):
            problems.append(f"env.commands.{platform}.report {problem}")
        if p2p and not c.get("report"):
            problems.append(f"env.commands.{platform} needs a JUnit report when there are pass_to_pass tests "
                            "(without one every test shares the test command's exit code)")

    verified = task["labels"].get("verified_on", [])
    if not _strings(verified):
        problems.append("labels.verified_on must be a list of platforms")
    elif task["split"] in ("test", "heldout") and set(verified) != set(cmds):
        problems.append(NOT_VERIFIED)
    return problems


def validate_all(tasks_dir: Path | None = None) -> tuple[list[dict], list[str]]:
    """Every task in every split, with a list of problems (file:line [id] problem)."""
    known = toolchains.names()
    tasks, problems, seen = [], [], set()
    root = tasks_dir or paths.TASKS_DIR
    for path in sorted(root.glob("*.jsonl")):
        for t in load_tasks(framework=path.stem, split="all", tasks_dir=root, problems=problems):
            found = validate(t, known)
            key = json.dumps(t.get("id"))  # an id of the wrong type is still comparable this way
            if key in seen:
                found.append(f"duplicate id '{t.get('id')}'")
            seen.add(key)
            problems += [f"{where(t)} {p}" for p in found]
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
