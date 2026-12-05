"""Full diffs: the whole PR commit, for `--context full` runs.

A task's input.diff is trimmed to the files and hunks around its labels. input.full_diff is the whole
commit, so the labelled code sits among every other change the PR made. Labels need no change: they use
new-file line numbers, which are the same in both. Two things are left out on purpose:
- noise no reviewer reads line by line: binary files, images and icons, asset catalogs, lockfiles, generated
  code, translations of UI strings into other languages, and Xcode project files;
- past a size cap (1,500 changed lines or 2,500 lines in all), the largest unlabelled files (labelled files are always kept).
A task whose full diff would equal its trimmed diff gets no full_diff; full mode then shows the diff.
"""

from __future__ import annotations

import re
import subprocess

from review_bench.core.diffs import changed_files, lines, new_file_lines
from review_bench.core.paths import work_dir
from review_bench.core.tasks import git_ref

CAP = 1500  # changed lines (added + removed) in the whole full diff
LINE_CAP = 2500  # all lines, context and headers included (a PR touching hundreds of files is mostly headers)

NOISE = re.compile(
    r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|Podfile\.lock|pubspec\.lock|Gemfile\.lock|Package\.resolved"
    r"|gradle\.lockfile|libs\.versions\.toml\.lock)$"
    r"|\.(g|freezed|gr|mocks|pb|generated)\.dart$|\.pbxproj$|\.xcstrings$|\.snap$"
    r"|(^|/)values-[a-z]{2}(-r?[A-Za-z]+)?/strings\.xml$"  # Android translations (values/strings.xml is kept)
    r"|(^|/)(?!en\.lproj|Base\.lproj)[A-Za-z_-]+\.lproj/"  # iOS translations
    r"|(^|/)(locales?|i18n|translations|l10n)/(?!en[._/]|en_US|app_en).+\.(po|json|arb|ya?ml|strings)$"  # JS / Dart translations
    r"|(^|/)intl_(?!en)[a-z_]+\.arb$|(^|/)app_(?!en)[a-z_]+\.arb$"
    r"|\.(png|jpe?g|gif|webp|pdf|ttf|otf|mp3|mp4|lottie|svg)$|\.xcassets/",  # images, fonts, icons and asset catalogs
    re.IGNORECASE,
)


CREATED_BY = re.compile(r"(?m)^([ +-]\s*(?://|\*|#)\s*Created by ).+?( on \S+\.?)$")


def scrub(text: str) -> str:
    """Xcode file headers name the person who created the file. The name is no use to a reviewer, so it is
    replaced in place (the line stays, so line numbers do not move)."""
    return CREATED_BY.sub(r"\1[name removed]\2", text)


def _blocks(repo_dir: str, commit: str) -> list[tuple[str, str, int]]:
    """(path, text, changed lines) for every file in the commit, in git's order."""
    out = subprocess.run(["git", "-C", repo_dir, "show", "--format=", "--find-renames", commit],
                         capture_output=True, check=True).stdout.decode("utf-8", errors="replace")
    out = scrub("\n".join(line for line in lines(out) if not line.startswith("index ")))
    blocks = []
    for text in re.split(r"(?m)^(?=diff --git )", out):
        if not text.strip():
            continue
        m = re.search(r"(?m)^\+\+\+ b/(.+?)\t?$", text) or re.match(r"diff --git a/.+? b/(.+)$", lines(text)[0])
        path = m.group(1) if m else ""
        changed = sum(1 for ln in lines(text)[1:] if ln[:1] in "+-" and not ln.startswith(("+++ ", "--- ")))
        blocks.append((path, text.rstrip("\n"), changed))
    return blocks


def build_full(task: dict, repo_dir: str | None = None, cap: int = CAP, line_cap: int = LINE_CAP) -> tuple[str | None, dict]:
    """(full diff or None if it would equal the trimmed diff, stats)."""
    src = task["source"]
    repo_dir = repo_dir or str(work_dir() / src["repo"].split("/")[-1])
    keep = {d["file"] for d in task["expected"].get("defects", [])}
    keep |= {a["file"] for d in task["expected"].get("defects", []) for a in d.get("alt_locations", [])}
    keep |= {a["file"] for a in task["expected"].get("also_valid") or []}
    keep |= set(changed_files(task["input"]["diff"]))
    blocks = _blocks(repo_dir, git_ref(task, "pr_commit"))
    missing = keep - {p for p, _, _ in blocks}
    if missing:
        raise ValueError(f"{task['id']}: commit {src['pr_commit']} does not change {sorted(missing)}")
    noise = [b for b in blocks if b[0] not in keep and (NOISE.search(b[0]) or "\nBinary files " in b[1])]
    rest = [b for b in blocks if b[0] not in keep and b not in noise]
    budget = cap - sum(c for p, _, c in blocks if p in keep)
    lines_left = line_cap - sum(len(lines(t)) for p, t, _ in blocks if p in keep)
    chosen = set()
    for p, text, c in sorted(rest, key=lambda b: b[2]):  # smallest first: keeps the most files under the caps
        n = len(lines(text))
        if c <= budget and n <= lines_left:
            chosen.add(p)
            budget -= c
            lines_left -= n
    kept = [b for b in blocks if b[0] in keep or b[0] in chosen]
    full = "\n".join(text for _, text, _ in kept)
    stats = {"files": len(blocks), "kept": len(kept), "noise": len(noise), "capped": len(rest) - len(chosen),
             "changed": sum(c for _, _, c in kept)}
    old, new = new_file_lines(task["input"]["diff"]), new_file_lines(full)
    moved = [k for k, v in old.items() if (new.get(k) or "")[1:] != v[1:]]  # a rename can turn "+" into " "
    if moved:
        raise ValueError(f"{task['id']}: {len(moved)} diff lines differ in the full diff, e.g. {moved[0]}")
    if new == old and len(changed_files(full)) == len(changed_files(task["input"]["diff"])):
        return None, stats
    return full, stats
