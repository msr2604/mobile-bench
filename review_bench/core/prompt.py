"""The reviewer prompt. Kept in core so every runner asks the same question."""

from __future__ import annotations

import re

from review_bench.core.packs import Pack
from review_bench.core.taxonomy import BUCKETS

CATEGORY_HELP = "\n".join(f"- {name}: {desc}" for name, desc in BUCKETS.items())

SYSTEM = f"""You are reviewing a pull request to a mobile app.
Find real problems a careful senior mobile engineer would block or flag.
Skip style, naming and architecture opinions; every extra finding counts as noise.
Categories:
{CATEGORY_HELP}

Each diff line that exists in the new file starts with its new-file line number; use that number.
Reply with a JSON array only. Each item:
{{"category": one of {list(BUCKETS)}, "file": "<path>", "line": <int>, "severity": "low|medium|high", "why": "<one sentence>"}}
Reply [] if the PR is fine."""


def system_prompt(lessons: list[str] | None = None) -> str:
    """The base prompt, plus accepted reviewer lessons for the 'learned' variant."""
    if not lessons:
        return SYSTEM
    tips = "\n".join(f"- {lesson}" for lesson in lessons)
    return f"{SYSTEM}\n\nLessons from earlier reviews:\n{tips}"


HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")


def number_diff(diff: str) -> str:
    """Prefix each context and added line with its line number in the new file; removed lines get none.

    Reviewers are tested on finding bugs, not on counting lines in long diffs."""
    out, n = [], None
    for line in diff.splitlines():
        m = HUNK.match(line)
        if m:
            n = int(m.group(1))
            out.append(line)
        elif n is None or line.startswith(("diff --git", "--- ", "+++ ", "\\")):
            out.append(line)
        elif line.startswith("-"):
            out.append(f"{'':>6} {line}")
        else:
            out.append(f"{n:>6} {line}")
            n += 1
    return "\n".join(out)


def task_prompt(task: dict, pack: Pack) -> str:
    inp = task["input"]
    parts = [f"App: {pack.reviewer_context} Platforms in this PR: {', '.join(task['platforms'])}."]
    if inp.get("spec"):
        parts.append(f"Spec:\n{inp['spec']}")
    parts.append(f"PR title: {inp['title']}")
    if inp.get("description"):
        parts.append(f"PR description: {inp['description']}")
    parts.append(f"Diff (new-file line numbers on the left):\n{number_diff(inp['diff'])}")
    return "\n\n".join(parts)
