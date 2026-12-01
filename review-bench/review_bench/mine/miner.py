"""List candidate "fix" commits in a cloned app repo, as a starting point for mined tasks.

A mined task is a commit that introduced a problem, paired with the later commit
that fixed it. This finds the fix side: commits that add or remove a telltale
string from the pack's `miner_signals` (for example `contentDescription =`).
A person then finds the commit that introduced the problem (`git blame` /
`git log -L` on the fixed lines), checks it, and writes the task.

`git log -S` lists commits where the count of the string changes, so you get both
commits that added a pattern and commits that removed one. Read each hit.
"""

from __future__ import annotations

import subprocess

from review_bench.core.packs import select_packs


def git(repo: str, *args: str) -> str:
    result = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"git {args[0]} failed in {repo}: {result.stderr.strip()}")
    return result.stdout


def candidates(repo: str, pack_id: str, since: str = "2025-01-01", buckets: list[str] | None = None):
    """Yield (bucket, sha, date, subject) per hit, each (bucket, sha) once."""
    pack = select_packs([pack_id])[0]
    seen: set[tuple[str, str]] = set()
    for bucket, needles in pack.miner_signals.items():
        if buckets and bucket not in buckets:
            continue
        for needle in needles:
            out = git(
                repo, "log", f"--since={since}", "--no-merges", "-S", needle,
                "--format=%H\t%ad\t%s", "--date=short", "--", *pack.file_globs,
            )
            for line in out.splitlines():
                sha, date, subject = (line.split("\t", 2) + ["", ""])[:3]
                if (bucket, sha) not in seen:
                    seen.add((bucket, sha))
                    yield bucket, sha, date, subject
