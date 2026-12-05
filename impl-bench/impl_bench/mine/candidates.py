"""Find candidate tasks in a local clone: commits that change app code together with test code.

Each candidate becomes a draft task line. A person then rewrites the problem statement, fills in the commands
and test ids, and runs `impl-bench verify` before the task is added to tasks/.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

TEST_PATH = re.compile(r"(^|/)(test|tests|androidTest|testDebug|__tests__|integration_test|[A-Za-z]+Tests)/"
                       r"|Tests?\.(swift|kt|java)$|_test\.dart$|\.(test|spec)\.(ts|tsx|js|jsx)$")
SOURCE_EXT = {
    "compose": (".kt",), "android_views": (".kt", ".java", ".xml"), "swiftui": (".swift",), "uikit": (".swift", ".m"),
    "flutter": (".dart",), "react_native": (".ts", ".tsx", ".js", ".jsx"),
}
TOOLCHAIN = {"compose": "android_gradle", "android_views": "android_gradle", "swiftui": "xcode", "uikit": "xcode",
             "flutter": "flutter", "react_native": "react_native"}
MERGE_LINE = re.compile(r"^Merge (pull request|branch) .*$", re.M)
TRAILERS = re.compile(r"^(Signed-off-by|Co-authored-by|Reviewed-by|Change-Id):.*$", re.I | re.M)


def _git(clone: Path, *args: str) -> str:
    # The user's and the machine's git configuration are not read, so they cannot change the output.
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True, check=True, env=env).stdout


def clean_message(text: str) -> str:
    text = MERGE_LINE.sub("", TRAILERS.sub("", text))
    text = re.sub(r"https?://\S+", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:1500]


def find(clone: Path, framework: str, since: str, max_files: int = 5, limit: int = 50) -> list[dict]:
    exts = SOURCE_EXT[framework]
    # First-parent history of the main branch: a pull request is one squash commit or one merge commit, and each is
    # compared with its first parent, the main branch just before it landed.
    log = _git(clone, "log", "--first-parent", f"--since={since}", "--format=%H %P")
    out = []
    for line in log.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        sha, parent = parts[0], parts[1]
        # -z: paths exactly as stored, so names with spaces or non-ASCII letters stay whole.
        files = [f for f in _git(clone, "diff", "--name-only", "-z", "--no-ext-diff", parent, sha).split("\0") if f]
        tests = [f for f in files if TEST_PATH.search(f)]
        code = [f for f in files if f not in tests and f.endswith(exts)]
        if tests and code and len(code) <= max_files:
            out.append({"sha": sha, "parent": parent, "tests": tests, "code": code,
                        "message": clean_message(_git(clone, "log", "-1", "--format=%B", sha))})
        if len(out) >= limit:
            break
    return out


def draft(c: dict, framework: str, repo: str, license: str, app_dir: str = "") -> dict:
    title = c["message"].splitlines()[0] if c["message"] else c["sha"][:10]
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or c["sha"][:10]
    return {
        "id": f"{framework.replace('_', '-')}-{slug}-{c['sha'][:7]}",
        "framework": framework,
        "kind": "bug_fix",
        "split": "dev",
        "source": {"repo": repo, "license": license, "base_commit": c["parent"], "gold_commit": c["sha"],
                   **({"app_dir": app_dir} if app_dir else {})},
        "input": {"problem_statement": c["message"]},
        "env": {"toolchain": TOOLCHAIN[framework], "commands": {}},
        "expected": {"fail_to_pass": [], "pass_to_pass": [], "test_files": c["tests"], "files_changed": len(c["code"])},
        "labels": {"created_by": "impl-bench mine", "verified_on": [],
                   "notes": "draft: rewrite the problem statement without naming the fix; add commands and test ids; verify"},
    }
