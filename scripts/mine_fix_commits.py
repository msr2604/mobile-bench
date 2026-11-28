"""List candidate "fix" commits in a cloned app repo, as a starting point for mined tasks.

A mined task is a PR that introduced a problem, paired with the later commit that
fixed it. This script finds the fix side: commits whose diff adds a telltale
string (for example `contentDescription =` or `accessibilityLabel`) in files of
the chosen framework. A human then finds the commit that introduced the problem
(`git log -L` or `git blame` on the fixed lines), checks it, and writes the task.

Usage:
    git clone https://github.com/android/nowinandroid work/nowinandroid
    python3 scripts/mine_fix_commits.py work/nowinandroid --framework compose --since 2025-06-01

Output: tab-separated  category, commit, date, subject  (one line per hit).

Note: `git log -S` lists commits where the number of occurrences of the string
changes, so you get both commits that introduced a pattern and commits that
fixed one. Read each hit; the subject line usually tells you which it is.
"""

from __future__ import annotations

import argparse
import subprocess

EXTENSIONS = {
    "compose": ["*.kt"],
    "android_views": ["*.kt", "*.java", "*.xml"],
    "swiftui": ["*.swift"],
    "uikit": ["*.swift", "*.m"],
    "flutter": ["*.dart"],
    "react_native": ["*.tsx", "*.ts", "*.jsx", "*.js"],
}

# Strings whose *addition* often marks a fix. Tune per repo; expect false hits.
SIGNALS = {
    "compose": {
        "accessibility": ["contentDescription =", "semantics {", "Modifier.clearAndSetSemantics"],
        "localization": ["stringResource(", "pluralStringResource("],
        "privacy": ["Timber.d(\"[REDACTED", "redact("],
        "performance_size": ["remember {", "derivedStateOf", "key("],
    },
    "android_views": {
        "accessibility": ["android:contentDescription", "importantForAccessibility"],
        "localization": ["@string/", "getString("],
    },
    "swiftui": {
        "accessibility": [".accessibilityLabel(", ".accessibilityHint(", ".accessibilityElement("],
        "localization": ["String(localized:", "LocalizedStringKey"],
        "privacy": ["privacy: .private", ".redacted("],
    },
    "uikit": {
        "accessibility": ["accessibilityLabel =", "isAccessibilityElement ="],
        "localization": ["NSLocalizedString("],
        "privacy": ["privacy: .private"],
    },
    "flutter": {
        "accessibility": ["Semantics(", "semanticsLabel:", "tooltip:"],
        "localization": ["AppLocalizations.of(", ".l10n."],
    },
    "react_native": {
        "accessibility": ["accessibilityLabel=", "accessibilityRole=", "aria-label="],
        "localization": ["t('", "t(\"", "<Trans"],
        "privacy": ["redact(", "sanitize("],
    },
}


def git(repo: str, *args: str) -> str:
    result = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:1])} failed in {repo}: {result.stderr.strip()}")
    return result.stdout


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("--framework", required=True, choices=sorted(SIGNALS))
    p.add_argument("--since", default="2025-01-01", help="only commits after this date (limits training-data overlap)")
    args = p.parse_args()

    seen: set[tuple[str, str]] = set()
    for category, needles in SIGNALS[args.framework].items():
        for needle in needles:
            out = git(
                args.repo, "log", f"--since={args.since}", "--no-merges", "-S", needle,
                "--format=%H\t%ad\t%s", "--date=short", "--", *EXTENSIONS[args.framework],
            )
            for line in out.splitlines():
                sha = line.split("\t", 1)[0]
                if (category, sha) not in seen:
                    seen.add((category, sha))
                    print(f"{category}\t{line}")


if __name__ == "__main__":
    main()
