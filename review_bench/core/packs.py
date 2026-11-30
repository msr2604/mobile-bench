"""Framework packs. A pack is a folder of data, not code: `packs/<id>/pack.json` + `tasks.jsonl`.

To use only one framework, select its pack. To add a framework, add a folder.
To split a framework out, copy its folder.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from review_bench.core.paths import packs_dir
from review_bench.core.taxonomy import BUCKETS

PLATFORMS = {"android", "ios"}
REQUIRED = ("id", "name", "platforms", "languages", "file_globs", "reviewer_context")


@dataclass(frozen=True)
class Pack:
    id: str
    name: str
    platforms: tuple[str, ...]
    languages: tuple[str, ...]
    file_globs: tuple[str, ...]
    reviewer_context: str
    path: Path
    miner_signals: dict = field(default_factory=dict)

    @property
    def tasks_file(self) -> Path:
        return self.path / "tasks.jsonl"


def pack_problems(data: dict, folder: Path) -> list[str]:
    problems = [f"missing '{k}'" for k in REQUIRED if k not in data]
    if problems:
        return problems
    if data["id"] != folder.name:
        problems.append(f"id '{data['id']}' does not match folder '{folder.name}'")
    bad = set(data["platforms"]) - PLATFORMS
    if bad or not data["platforms"]:
        problems.append(f"platforms must be a non-empty subset of {sorted(PLATFORMS)}")
    for bucket in data.get("miner_signals", {}):
        if bucket not in BUCKETS:
            problems.append(f"miner_signals uses unknown bucket '{bucket}'")
    return problems


def load_packs(root: Path | None = None) -> dict[str, Pack]:
    root = root or packs_dir()
    packs: dict[str, Pack] = {}
    for manifest in sorted(root.glob("*/pack.json")):
        data = json.loads(manifest.read_text(encoding="utf-8"))
        problems = pack_problems(data, manifest.parent)
        if problems:
            raise ValueError(f"{manifest}: " + "; ".join(problems))
        packs[data["id"]] = Pack(
            id=data["id"],
            name=data["name"],
            platforms=tuple(data["platforms"]),
            languages=tuple(data["languages"]),
            file_globs=tuple(data["file_globs"]),
            reviewer_context=data["reviewer_context"],
            path=manifest.parent,
            miner_signals=data.get("miner_signals", {}),
        )
    return packs


def select_packs(ids: list[str] | None = None, platform: str | None = None, root: Path | None = None) -> list[Pack]:
    """Pick packs by id and/or platform. No arguments means every pack."""
    packs = load_packs(root)
    if ids:
        unknown = [i for i in ids if i not in packs]
        if unknown:
            raise ValueError(f"unknown pack(s) {unknown}; available: {sorted(packs)}")
        chosen = [packs[i] for i in ids]
    else:
        chosen = list(packs.values())
    if platform:
        if platform not in PLATFORMS:
            raise ValueError(f"unknown platform '{platform}'")
        chosen = [p for p in chosen if platform in p.platforms]
    return chosen
