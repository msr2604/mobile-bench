"""Source checkouts for agents and for scoring.

The agent never gets the source repository's history: its folder is an export of the base commit with a fresh
one-commit git repository, so the real fix cannot be found with `git log` or `git show`. Scoring uses a second
export of the base commit with the agent's patch applied and the hidden test files copied in from the fix.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from impl_bench.core import paths
from impl_bench.core.tasks import DEMO_REPO

IDENTITY = {"GIT_AUTHOR_NAME": "impl-bench", "GIT_AUTHOR_EMAIL": "impl-bench@localhost",
            "GIT_COMMITTER_NAME": "impl-bench", "GIT_COMMITTER_EMAIL": "impl-bench@localhost",
            "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
SAFE_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    r = subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True,
                       env={**os.environ, **IDENTITY})
    if r.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {r.stderr.decode(errors='replace').strip()[:500]}")
    return r.stdout


def clone(repo: str) -> Path:
    """A cached clone of the task's source repository (or the built demo repository)."""
    if repo.startswith(DEMO_REPO):
        return _demo_repo(repo[len(DEMO_REPO):])
    if not SAFE_REPO.match(repo):
        raise ValueError(f"source.repo must be owner/name, got {repo!r}")
    dest = paths.cache_dir() / "repos" / repo.replace("/", "__")
    if not (dest / ".git").exists() and not (dest / "HEAD").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--bare", "--filter=blob:none", f"https://github.com/{repo}.git", str(dest)],
                       check=True)
    return dest


def ensure_commit(repo: Path, commit: str) -> None:
    try:
        git(repo, "cat-file", "-e", f"{commit}^{{commit}}")
    except RuntimeError:
        git(repo, "fetch", "--filter=blob:none", "origin", commit)


def _demo_repo(name: str) -> Path:
    """A two-commit repository built from demo/<name>/base and demo/<name>/gold, tagged base and gold.

    Built once per version of the demo files, into a temporary folder that is then renamed into place.
    """
    src = paths.DEMO_DIR / name
    if not (src / "base").is_dir() or not (src / "gold").is_dir():
        raise FileNotFoundError(f"no demo named {name!r} in {paths.DEMO_DIR}")
    digest = hashlib.sha256()
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        digest.update(f.relative_to(src).as_posix().encode() + b"\0" + f.read_bytes())
    dest = paths.cache_dir() / "demo" / f"{name}-{digest.hexdigest()[:12]}"
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=dest.parent))
    git(tmp, "init", "-q")
    for step in ("base", "gold"):
        shutil.copytree(src / step, tmp, dirs_exist_ok=True)
        git(tmp, "add", "-A")
        git(tmp, "commit", "-qm", step)
        git(tmp, "tag", step)
    try:
        tmp.rename(dest)
    except OSError:  # built by someone else meanwhile
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def export(repo: Path, commit: str, dest: Path) -> None:
    """Write the files of one commit into dest, without history, as a normal checkout would.

    A checkout rather than `git archive`, so export-ignore and export-subst attributes do not change the files, and
    symlinks and Git LFS (when installed) behave as in a developer's clone. Submodules are cloned at their recorded
    commits, also without history.
    """
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, **IDENTITY, "GIT_INDEX_FILE": str(Path(tmp) / "index")}
        r = subprocess.run(["git", f"--git-dir={_git_dir(repo)}", f"--work-tree={dest}", "checkout", "-f", commit,
                            "--", "."], capture_output=True, env=env)
        if r.returncode != 0:
            raise RuntimeError(f"checkout of {commit} failed: {r.stderr.decode(errors='replace').strip()[:500]}")
    _submodules(repo, commit, dest)


def _git_dir(repo: Path) -> Path:
    return repo / ".git" if (repo / ".git").exists() else repo


def _submodules(repo: Path, commit: str, dest: Path) -> None:
    if not (dest / ".gitmodules").exists():
        return
    config = subprocess.run(["git", "config", "-f", str(dest / ".gitmodules"), "--get-regexp", r"^submodule\..*\.(path|url)$"],
                            capture_output=True, text=True).stdout
    names: dict[str, dict] = {}
    for line in config.splitlines():
        key, _, value = line.partition(" ")
        name, key_name = key[len("submodule."):].rsplit(".", 1)
        names.setdefault(name, {})[key_name] = value
    urls = {v["path"]: v["url"] for v in names.values() if "path" in v and "url" in v}
    for line in git(repo, "ls-tree", "-r", commit).decode().splitlines():
        meta, _, path = line.partition("\t")
        _mode, kind, sha = meta.split()
        if kind != "commit" or path not in urls:
            continue
        target = dest / path
        if not target.resolve().is_relative_to(dest.resolve()):
            raise ValueError(f"submodule outside the checkout: {path}")
        shutil.rmtree(target, ignore_errors=True)
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", urls[path], str(target)], check=True)
        git(target, "checkout", "-q", sha)
        shutil.rmtree(target / ".git")


def snapshot(dest: Path) -> str:
    """Make dest a fresh one-commit repository and return that commit, the agent's starting point.

    Every file is added, even ones .gitignore matches: the export holds only files the source repository tracks, and
    an agent's edits to a tracked-but-ignored file must reach its patch.
    """
    git(dest, "init", "-q")
    git(dest, "add", "-A", "--force")
    git(dest, "commit", "-qm", "base", "--allow-empty")
    return git(dest, "rev-parse", "HEAD").decode().strip()


def patch_since(dest: Path, base: str) -> bytes:
    """Everything the agent changed, committed or not, as a binary git diff (ignored files left out)."""
    git(dest, "add", "-A")
    return git(dest, "diff", "--cached", "--binary", base)


def apply_patch(dest: Path, patch: bytes) -> str | None:
    """Apply a patch; returns an error message, or None when it applied (or was empty)."""
    if not patch.strip():
        return None
    r = subprocess.run(["git", "apply", "--binary", "--whitespace=nowarn", "-"], cwd=dest, input=patch,
                       capture_output=True)
    return None if r.returncode == 0 else r.stderr.decode(errors="replace")[:1000]


def copy_files_from(repo: Path, commit: str, files: list[str], dest: Path) -> None:
    """Put each file as it is at commit into dest; remove it from dest if the commit does not have it."""
    for rel in files:
        target = dest / rel
        if not target.resolve().is_relative_to(dest.resolve()):
            raise ValueError(f"test file outside the checkout: {rel}")
        try:
            content = git(repo, "show", f"{commit}:{rel}")
        except RuntimeError:
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def changed_files(repo: Path, base: str, gold: str) -> list[str]:
    return git(repo, "diff", "--name-only", base, gold).decode().split()
