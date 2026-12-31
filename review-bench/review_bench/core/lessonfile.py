"""Lesson files: the contract between the learning loop and its readers (runner, product planner).

A lesson is a Markdown file with a small front matter block, stored in
`lessons/<status>/<id>.md`. Front matter values are JSON, one key per line.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from review_bench.core.paths import lessons_dir, local_lessons_dir

STATUSES = ("proposed", "accepted", "rejected")
# reviewer: tips for the reviewer prompt ('learned' variant only; dev-split evidence only)
# authoring: how to write and label tasks; scoring: how answers are matched; tooling: the harness
SCOPES = ("reviewer", "authoring", "scoring", "tooling")


@dataclass
class Lesson:
    id: str
    title: str
    scope: str
    status: str = "proposed"
    lesson: str = ""  # the generic statement: no task ids, file paths, repos or model names
    why: str = ""
    how_to_apply: str = ""
    seen: int = 1
    first_seen: str = ""
    last_seen: str = ""
    source_splits: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)  # run ids and task ids; kept out of the statement
    trials: list[dict] = field(default_factory=list)  # lesson trials: base vs with-lesson scores on the dev split
    reporters: list[str] = field(default_factory=list)  # who saw this lesson (GitHub logins from shared bundles; "local")

    def to_markdown(self) -> str:
        meta = {k: v for k, v in asdict(self).items() if k not in ("lesson", "why", "how_to_apply")}
        head = "\n".join(f"{k}: {json.dumps(v)}" for k, v in meta.items())
        return (
            f"---\n{head}\n---\n\n## Lesson\n\n{self.lesson}\n\n"
            f"## Why\n\n{self.why}\n\n## How to apply\n\n{self.how_to_apply}\n"
        )

    @classmethod
    def from_markdown(cls, text: str) -> Lesson:
        _, head, body = text.split("---\n", 2)
        meta = {}
        for line in head.strip().splitlines():
            key, value = line.split(": ", 1)
            meta[key] = json.loads(value)
        sections = {}
        current = None
        for line in body.splitlines():
            if line.startswith("## "):
                current = line[3:].strip().lower().replace(" ", "_")
                sections[current] = []
            elif current:
                sections[current].append(line)
        for name in ("lesson", "why", "how_to_apply"):
            meta[name] = "\n".join(sections.get(name, [])).strip()
        return cls(**{k: v for k, v in meta.items() if k in cls.__dataclass_fields__})  # newer files may add keys


SPECIFIC = [
    (re.compile(r"\b[\w./-]+\.(kt|kts|java|xml|swift|m|h|mm|dart|tsx?|jsx?|gradle|plist)\b"), "file path"),
    (re.compile(r"\bline\s+\d+", re.IGNORECASE), "line number"),
    (re.compile(r"https?://|github\.com", re.IGNORECASE), "link or repo"),
    (re.compile(r"`|\b[a-z]+[A-Z][A-Za-z0-9]*\b|\b\w+\.\w+\(|\b[a-z]+_[a-z_]+\b"), "code identifier"),
    (re.compile(r"\b(claude|gpt|gemini|llama|mistral|qwen|deepseek|mockllm|sonnet|opus|haiku|fable)\b", re.IGNORECASE), "model name"),
]


MAX_LESSON = 400


def _breaks_the_file(value: str) -> bool:
    """Would this text be read back as something else? A second line, or a heading, can open a new
    `## Lesson` section and replace the lesson that was checked. Lines are split as from_markdown splits them."""
    return len(value.strip().splitlines()) > 1 or value.lstrip().startswith("#")


def lint(lesson: Lesson, task_ids: set[str] = frozenset()) -> list[str]:
    """Problems that make a lesson specific to one run instead of generic."""
    parts = {"title": lesson.title, "lesson": lesson.lesson, "why": lesson.why, "how_to_apply": lesson.how_to_apply}
    text = " ".join(parts.values())
    problems = [f"mentions a {what}" for pattern, what in SPECIFIC if pattern.search(text)]
    problems += [f"mentions task id '{t}'" for t in task_ids if t and t in text]
    if len(lesson.lesson) < 40:
        problems.append("lesson statement is too short to be useful")
    # The lesson goes into the reviewer's system prompt word for word, so it stays one short sentence or two.
    if len(lesson.lesson) > MAX_LESSON or _breaks_the_file(lesson.lesson):
        problems.append(f"lesson statement must be one line of at most {MAX_LESSON} characters")
    problems += [f"{name} must be one line that does not start a heading"
                 for name, value in parts.items() if name != "lesson" and _breaks_the_file(value)]
    return problems




SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def lesson_path(lesson: Lesson, root: Path | None = None) -> Path:
    if not SAFE_ID.match(lesson.id) or ".." in lesson.id:
        raise ValueError(f"unsafe lesson id {lesson.id!r}")
    return (root or lessons_dir()) / lesson.status / f"{lesson.id}.md"


def save(lesson: Lesson, root: Path | None = None) -> Path:
    if lesson.scope not in SCOPES or lesson.status not in STATUSES:
        raise ValueError(f"bad scope/status: {lesson.scope}/{lesson.status}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", str(lesson.id)) or ".." in lesson.id:
        raise ValueError(f"bad lesson id (it becomes a file name): {lesson.id!r}")
    root = root or lessons_dir()
    for status in STATUSES:  # a lesson lives in exactly one status folder
        old = root / status / f"{lesson.id}.md"
        if old.exists() and status != lesson.status:
            old.unlink()
    path = lesson_path(lesson, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(lesson.to_markdown(), encoding="utf-8")
    return path


def load_all(root: Path | None = None, status: str | None = None) -> list[Lesson]:
    root = root or lessons_dir()
    statuses = [status] if status else list(STATUSES)
    out = []
    for s in statuses:
        for path in sorted((root / s).glob("*.md")):
            out.append(Lesson.from_markdown(path.read_text(encoding="utf-8")))
    return out


def load_merged(status: str | None = None) -> list[Lesson]:
    """Shipped and local lessons together, one per id.

    A decision made upstream (accepted or rejected in the shipped set) wins. Otherwise the local copy
    wins, carrying the shipped lesson's trials plus your own."""
    shipped = {x.id: x for x in load_all(lessons_dir())}
    local = {x.id: x for x in load_all(local_lessons_dir())}
    out = []
    for lesson_id in sorted(shipped.keys() | local.keys()):
        s, mine = shipped.get(lesson_id), local.get(lesson_id)
        if s and (s.status in ("accepted", "rejected") or not mine):
            chosen = s
        else:
            chosen = mine
            if s:
                known = {(t.get("reporter"), t.get("base_run")) for t in mine.trials}
                chosen.trials = mine.trials + [t for t in s.trials if (t.get("reporter"), t.get("base_run")) not in known]
        if status is None or chosen.status == status:
            out.append(chosen)
    return out


def reviewer_tips(root: Path | None = None) -> list[str]:
    """Accepted reviewer lessons learned only from dev-split evidence: safe to add to the prompt."""
    lessons = load_all(root, "accepted") if root else load_merged("accepted")
    return [
        lesson.lesson
        for lesson in lessons
        if lesson.scope == "reviewer" and lesson.source_splits and set(lesson.source_splits) <= {"dev"}
    ]
