"""The reviewer prompt. Kept in core so every runner asks the same question."""

from __future__ import annotations

from review_bench.core.diffs import number_diff
from review_bench.core.packs import Pack
from review_bench.core.taxonomy import BUCKETS

CATEGORY_HELP = "\n".join(f"- {name}: {desc}" for name, desc in BUCKETS.items())

SYSTEM = f"""You are reviewing a pull request to a mobile app.
Find real problems a careful senior mobile engineer would block or flag.
Skip style, naming and architecture opinions; every extra finding counts as noise.
Categories:
{CATEGORY_HELP}

The diff may show only part of the pull request; judge what it shows.
Each diff line that exists in the new file starts with its new-file line number; use that number.
Reply with a JSON array only, at most 5 items, most important first. Each item:
{{"category": one of {list(BUCKETS)}, "file": "<path>", "line": <int>, "severity": "low|medium|high", "why": "<one sentence>"}}
Reply [] if the PR is fine."""


def system_prompt(lessons: list[str] | None = None) -> str:
    """The base prompt, plus accepted reviewer lessons for the 'learned' variant."""
    if not lessons:
        return SYSTEM
    tips = "\n".join(f"- {lesson}" for lesson in lessons)
    return f"{SYSTEM}\n\nLessons from earlier reviews:\n{tips}"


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
