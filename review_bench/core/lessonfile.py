"""Lesson files: the contract between the learning loop and its readers (runner, product planner).

A lesson is a Markdown file with a small front matter block, stored in
`lessons/<status>/<id>.md`. Front matter values are JSON, one key per line.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from review_bench.core.paths import lessons_dir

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

    def to_markdown(self) -> str:
        meta = {k: v for k, v in asdict(self).items() if k not in ("lesson", "why", "how_to_apply")}
        head = "\n".join(f"{k}: {json.dumps(v)}" for k, v in meta.items())
        return (
            f"---\n{head}\n---\n\n## Lesson\n\n{self.lesson}\n\n"
            f"## Why\n\n{self.why}\n\n## How to apply\n\n{self.how_to_apply}\n"
        )

    @classmethod
    def from_markdown(cls, text: str) -> "Lesson":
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
        return cls(**meta)


def lesson_path(lesson: Lesson, root: Path | None = None) -> Path:
    return (root or lessons_dir()) / lesson.status / f"{lesson.id}.md"


def save(lesson: Lesson, root: Path | None = None) -> Path:
    if lesson.scope not in SCOPES or lesson.status not in STATUSES:
        raise ValueError(f"bad scope/status: {lesson.scope}/{lesson.status}")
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


def reviewer_tips(root: Path | None = None) -> list[str]:
    """Accepted reviewer lessons learned only from dev-split evidence: safe to add to the prompt."""
    return [
        lesson.lesson
        for lesson in load_all(root, "accepted")
        if lesson.scope == "reviewer" and lesson.source_splits and set(lesson.source_splits) <= {"dev"}
    ]
