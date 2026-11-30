"""Draft, check and store lessons.

Lessons must help everyone, not one run: the statement names buckets and kinds of
defects, never task ids, file paths, line numbers, repos or model names. Those
belong in `evidence` only. `lint()` enforces this before anything is saved.
"""

from __future__ import annotations

import re
from datetime import date

from review_bench.core import lessonfile
from review_bench.core.lessonfile import Lesson
from review_bench.core.taxonomy import BUCKETS, tags_for
from review_bench.learn.observe import Observation

SPECIFIC = [
    (re.compile(r"\b[\w./-]+\.(kt|kts|java|xml|swift|m|h|mm|dart|tsx?|jsx?|gradle|plist)\b"), "file path"),
    (re.compile(r"\bline\s+\d+", re.I), "line number"),
    (re.compile(r"https?://|github\.com", re.I), "link or repo"),
    (re.compile(r"\b(claude|gpt|gemini|llama|mistral|qwen|deepseek|mockllm|sonnet|opus|haiku)\b", re.I), "model name"),
]


def lint(lesson: Lesson, task_ids: set[str] = frozenset()) -> list[str]:
    """Problems that make a lesson specific to one run instead of generic."""
    text = " ".join([lesson.title, lesson.lesson, lesson.why, lesson.how_to_apply])
    problems = [f"mentions a {what}" for pattern, what in SPECIFIC if pattern.search(text)]
    problems += [f"mentions task id '{t}'" for t in task_ids if t and t in text]
    if len(lesson.lesson) < 40:
        problems.append("lesson statement is too short to be useful")
    return problems


def _human(bucket: str) -> str:
    return bucket.replace("_", " ")


def _tag_list(bucket: str) -> str:
    return ", ".join(t.replace("_", " ") for t in tags_for(bucket)[:6])


def draft(o: Observation) -> Lesson:
    """A template lesson for one observation. Wording is generic by construction."""
    f = o.facts
    if o.kind == "parse_failures":
        title = "Reviewer replies that cannot be parsed"
        text = ("Some reviewers wrap the JSON answer in prose or code fences, or return nothing parseable. "
                "Ask for a JSON array only, extract the first array, and report parse failures separately from misses.")
        why = f"Parse failures hit {f['rate']:.0%} of task attempts; counted as misses they make a reviewer look weaker than it is."
        how = "Runner and reports: keep a parse-failure count on every run card and show it next to recall."
    elif o.kind == "line_off":
        b = _human(f["bucket"])
        side = "before" if f["before"] * 2 >= o.count else "after"
        title = f"Reviewers point a few lines off on {b} defects"
        text = (f"For {b} defects, reviewers often point a few lines {side} the labelled line, usually at the start of the "
                "statement or block that holds the problem. Label the line a fix would change, and report file-level recall "
                "next to line-level recall.")
        why = f"Seen {o.count} times with a typical offset of {abs(f['median_delta'])} lines, just outside the matching tolerance."
        how = "Task authoring: for multi-line elements, label the line inside the element where the fix lands. Scoring: consider per-bucket tolerance."
    elif o.kind == "wrong_bucket":
        a, g = _human(f["expected"]), _human(f["given"])
        title = f"Boundary between {a} and {g} is unclear"
        text = (f"Reviewers put defects that the answer key files under {a} into {g}. "
                f"Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.")
        why = f"Seen {o.count} times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement."
        how = "Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary."
    elif o.kind == "always_missed":
        title = "Some defects are missed by every reviewer"
        text = ("When every reviewer misses a defect across several runs, re-check that it is visible in the diff alone and that "
                "the PR text gives the context a reviewer needs. If it is fair, keep it and mark it as a hard task.")
        why = f"{o.count} task(s) scored zero for every model that tried them."
        how = "Labelling: re-run the AI check on these tasks with the question 'can this be found from the diff alone?'."
    elif o.kind == "noisy_bucket":
        b = _human(f["bucket"])
        title = f"Too many {b} findings outside the answer key"
        text = (f"Raise a {b} finding only when the changed lines show the problem. Do not flag {b} issues that might exist "
                "elsewhere in the app or that depend on code not in the diff.")
        why = f"About {f['per_task']} unmatched {b} findings per task on the dev split. Some may be real unlabelled defects: sample them."
        how = "Reviewer prompt ('learned' variant). Labelling: sample these findings for real defects missing from the key."
    elif o.kind == "weak_bucket":
        b = f["bucket"]
        title = f"Reviewers often miss {_human(b)} problems"
        text = (f"Check every change for {_human(b)} problems ({BUCKETS[b].lower()}). Typical ones: {_tag_list(b)}.")
        why = f"Recall on {_human(b)} defects was {f['recall']:.0%} across {o.count} dev-split defects."
        how = "Reviewer prompt ('learned' variant)."
    else:
        raise ValueError(f"unknown observation kind {o.kind}")
    return Lesson(id=o.key, title=title, scope=o.scope, lesson=text, why=why, how_to_apply=how)


def update_store(observations: list[Observation], task_ids: set[str] = frozenset(), root=None) -> dict:
    """Create or refresh lessons. Idempotent: counts come from all cards, not increments.

    Rejected lessons stay rejected (their counts still update). Returns a summary.
    """
    existing = {lesson.id: lesson for lesson in lessonfile.load_all(root)}
    today = date.today().isoformat()
    summary = {"new": [], "updated": [], "skipped": [], "retired": []}
    current = {o.key for o in observations}
    for lesson in existing.values():  # proposed lessons whose pattern is gone are retired; decided ones stay
        if lesson.status == "proposed" and lesson.id not in current:
            (lessonfile.lesson_path(lesson, root)).unlink(missing_ok=True)
            summary["retired"].append(lesson.id)
    for o in observations:
        fresh = draft(o)
        problems = lint(fresh, task_ids)
        if problems:
            summary["skipped"].append(f"{o.key}: {'; '.join(problems)}")
            continue
        old = existing.get(o.key)
        if old:
            if old.status == "proposed":  # wording of accepted/rejected lessons is the maintainer's; keep it
                old.title, old.lesson, old.why, old.how_to_apply = fresh.title, fresh.lesson, fresh.why, fresh.how_to_apply
            changed = old.seen != o.count
            old.seen, old.last_seen = o.count, today if changed else old.last_seen
            old.source_splits = sorted(set(old.source_splits) | o.splits)
            old.evidence = o.evidence[-20:]
            lessonfile.save(old, root)
            if changed:
                summary["updated"].append(o.key)
        else:
            fresh.seen, fresh.first_seen, fresh.last_seen = o.count, today, today
            fresh.source_splits, fresh.evidence = sorted(o.splits), o.evidence[-20:]
            lessonfile.save(fresh, root)
            summary["new"].append(o.key)
    return summary


def set_status(lesson_id: str, status: str, root=None) -> Lesson:
    for lesson in lessonfile.load_all(root):
        if lesson.id == lesson_id:
            if status == "accepted" and lesson.scope == "reviewer" and not set(lesson.source_splits) <= {"dev"}:
                raise ValueError("reviewer lessons may only come from dev-split evidence")
            lesson.status = status
            lessonfile.save(lesson, root)
            return lesson
    raise KeyError(lesson_id)


def export_markdown(root=None) -> str:
    """Accepted and proposed lessons without evidence, ready to share upstream as an issue or PR."""
    parts = ["# Lessons to share\n"]
    for lesson in lessonfile.load_all(root):
        if lesson.status == "rejected":
            continue
        parts.append(f"## {lesson.title}\n\n- scope: {lesson.scope}\n- status: {lesson.status}\n- seen: {lesson.seen}\n\n"
                     f"{lesson.lesson}\n\n**Why:** {lesson.why}\n\n**How to apply:** {lesson.how_to_apply}\n")
    return "\n".join(parts)
