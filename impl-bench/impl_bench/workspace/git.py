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
from pathlib import Path, PurePosixPath

from impl_bench.core import paths
from impl_bench.core.tasks import DEMO_REPO

IDENTITY = {"GIT_AUTHOR_NAME": "impl-bench", "GIT_AUTHOR_EMAIL": "impl-bench@localhost",
            "GIT_COMMITTER_NAME": "impl-bench", "GIT_COMMITTER_EMAIL": "impl-bench@localhost",
            "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
SAFE_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
# The user's and the machine's git configuration must not change what the harness does (diff.noprefix,
# diff.external, core.hooksPath, commit.gpgsign, ...), so no harness git call reads them.
NO_USER_CONFIG = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
# For git calls that read a folder an agent has written to: never start a program the folder names.
NO_PROGRAMS = ("-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null")
PLAIN_DIFF = ("--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/")
PATCH_TIMEOUT_S = 600
REGULAR_FILE = {b"100644": 0o644, b"100755": 0o755}


def env(**extra: str) -> dict[str, str]:
    """The environment of every harness git call: a fixed identity and no user or system git configuration."""
    return {**os.environ, **IDENTITY, **NO_USER_CONFIG, **extra}


def git(repo: Path, *args: str, data: bytes | None = None, options: tuple[str, ...] = (),
        timeout: int | None = None) -> bytes:
    """Run `git <options> <args>` in repo and return its output. options go before the git command's name."""
    try:
        r = subprocess.run(["git", "-C", str(repo), *options, *args], input=data, capture_output=True, env=env(),
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"git {args[0]} timed out after {timeout}s") from None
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
                       check=True, env=env())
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
        r = subprocess.run(["git", f"--git-dir={_git_dir(repo)}", f"--work-tree={dest}", *_lfs(), "checkout", "-f",
                            commit, "--", "."], capture_output=True, env=env(GIT_INDEX_FILE=str(Path(tmp) / "index")))
        if r.returncode != 0:
            raise RuntimeError(f"checkout of {commit} failed: {r.stderr.decode(errors='replace').strip()[:500]}")
    _submodules(repo, commit, dest)


def _git_dir(repo: Path) -> Path:
    return repo / ".git" if (repo / ".git").exists() else repo


def _lfs() -> list[str]:
    """Git LFS is normally switched on in the user's git configuration, which the harness does not read."""
    if not shutil.which("git-lfs"):
        return []
    return ["-c", "filter.lfs.smudge=git-lfs smudge -- %f", "-c", "filter.lfs.process=git-lfs filter-process",
            "-c", "filter.lfs.required=true"]


def _submodules(repo: Path, commit: str, dest: Path) -> None:
    if not (dest / ".gitmodules").exists():
        return
    config = subprocess.run(["git", "config", "-f", str(dest / ".gitmodules"), "--get-regexp", r"^submodule\..*\.(path|url)$"],
                            capture_output=True, text=True, env=env()).stdout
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
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", urls[path], str(target)],
                       check=True, env=env())
        git(target, "checkout", "-q", sha)
        shutil.rmtree(target / ".git")


def snapshot(dest: Path) -> str:
    """Make dest a fresh one-commit repository and return that commit, the agent's starting point.

    Every file is added, even ones .gitignore matches: the export holds only files the source repository tracks, and
    an agent's edits to a tracked-but-ignored file must reach its patch.

    The harness keeps its own copy of the new .git folder next to dest. The agent's patch is made with that copy,
    so nothing the agent writes into its .git (configuration, hooks, a rewritten history) is used.
    """
    git(dest, "init", "-q")
    git(dest, "add", "-A", "--force")
    git(dest, "commit", "-qm", "base", "--allow-empty")
    own = _own_git_dir(dest)
    shutil.rmtree(own, ignore_errors=True)
    shutil.copytree(dest / ".git", own)
    return git(dest, "rev-parse", "HEAD").decode().strip()


def _own_git_dir(dest: Path) -> Path:
    return dest.parent / f"{dest.name}.harness.git"


def patch_since(dest: Path, base: str) -> bytes:
    """Everything the agent changed, committed or not, as a binary git diff (ignored files left out)."""
    own = (f"--git-dir={_own_git_dir(dest)}", f"--work-tree={dest}", *NO_PROGRAMS)
    git(dest, "add", "-A", options=own, timeout=PATCH_TIMEOUT_S)
    return git(dest, "diff", "--cached", "--binary", *PLAIN_DIFF, base, options=own, timeout=PATCH_TIMEOUT_S)


def apply_patch(dest: Path, patch: bytes) -> str | None:
    """Apply a patch; returns an error message, or None when it applied (or was empty).

    dest is not a git repository. If a folder above it is one (a temporary folder inside a repository), git would
    treat dest as a subfolder of that repository and skip the patch without an error, so the search stops at dest.
    """
    if not patch.strip():
        return None
    r = subprocess.run(["git", "apply", "--binary", "--whitespace=nowarn", "-"], cwd=dest, input=patch,
                       capture_output=True, env=env(GIT_CEILING_DIRECTORIES=str(dest.resolve().parent)))
    return None if r.returncode == 0 else r.stderr.decode(errors="replace")[:1000]


def copy_files_from(repo: Path, commit: str, files: list[str], dest: Path) -> None:
    """Put each file as it is at commit into dest; remove it from dest if the commit does not have it.

    Only regular files are copied, with their executable bit. A folder, symlink or submodule is an error.
    """
    for rel in files:
        target = dest / rel
        if not target.parent.resolve().is_relative_to(dest.resolve()):
            raise ValueError(f"test file outside the checkout: {rel}")
        if target.is_symlink():  # left by the agent's patch; write the file itself, not what the link points to
            target.unlink()
        if not target.resolve().is_relative_to(dest.resolve()):
            raise ValueError(f"test file outside the checkout: {rel}")
        path = PurePosixPath(rel).as_posix()
        entry = git(repo, "ls-tree", "-z", commit, "--", path)  # fails on a bad commit or a broken repository
        if not entry:  # the fix does not have this file
            target.unlink(missing_ok=True)
            continue
        meta, _, name = entry.rstrip(b"\0").partition(b"\t")
        mode, _kind, sha = meta.split()
        if name != path.encode() or mode not in REGULAR_FILE:
            raise ValueError(f"test file is not a regular file at the fix: {rel}")
        content = git(repo, "cat-file", "blob", sha.decode())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        target.chmod(REGULAR_FILE[mode])


def changed_files(repo: Path, base: str, gold: str) -> list[str]:
    """Paths the fix changed, exactly as git stores them (spaces and non-ASCII names included)."""
    out = git(repo, "diff", "--name-only", "-z", "--no-ext-diff", base, gold).decode()
    return [f for f in out.split("\0") if f]
