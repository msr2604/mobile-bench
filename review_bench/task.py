"""Inspect AI task for Mobile Review Bench.

Score per task = share of expected defects found (category + file + line within
LINE_TOLERANCE). Also reported: false positives per task and recall on
high-severity defects only.
"""

from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.scorer import Metric, SampleScore, Score, Target, mean, metric, scorer
from inspect_ai.solver import TaskState, generate, system_message

from review_bench.tasks import CATEGORIES, load_tasks
from review_bench.taxonomy import BUCKETS

LINE_TOLERANCE = 2
CATEGORY_HELP = "\n".join(f"- {name}: {desc}" for name, desc in BUCKETS.items())

SYSTEM = f"""You are reviewing a pull request to a mobile app ({{framework}}, {{platforms}}).
Find real problems a careful senior mobile engineer would block or flag.
Skip style, naming and architecture opinions; every extra finding counts as noise.
Categories:
{CATEGORY_HELP}

Line numbers refer to the new version of each file.
Reply with a JSON array only. Each item:
{{{{"category": one of {sorted(CATEGORIES)}, "file": "<path>", "line": <int>, "severity": "low|medium|high", "why": "<one sentence>"}}}}
Reply [] if the PR is fine."""


def _sample(t: dict) -> Sample:
    inp = t["input"]
    parts = []
    if inp.get("spec"):
        parts.append(f"Spec:\n{inp['spec']}")
    parts.append(f"PR title: {inp['title']}")
    if inp.get("description"):
        parts.append(f"PR description: {inp['description']}")
    parts.append(f"Diff:\n{inp['diff']}")
    return Sample(
        id=t["id"],
        input="\n\n".join(parts),
        target=json.dumps(t["expected"]["defects"]),
        metadata={"framework": t["framework"], "platforms": ", ".join(t["platforms"]), "origin": t["origin"]},
    )


def _findings(text: str) -> list[dict]:
    match = re.search(r"\[.*\]", text, flags=re.DOTALL)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    return [i for i in items if isinstance(i, dict)]


def _hit(finding: dict, expected: dict) -> bool:
    try:
        line = int(finding.get("line", -999))
    except (TypeError, ValueError):
        return False
    same_file = PurePosixPath(str(finding.get("file", ""))).name == PurePosixPath(expected["file"]).name
    return finding.get("category") == expected["category"] and same_file and abs(line - expected["line"]) <= LINE_TOLERANCE


@metric
def false_positives() -> Metric:
    def compute(scores: list[SampleScore]) -> float:
        return sum((s.score.metadata or {}).get("false_positives", 0) for s in scores) / max(len(scores), 1)

    return compute


@metric
def high_severity_recall() -> Metric:
    def compute(scores: list[SampleScore]) -> float:
        found = sum((s.score.metadata or {}).get("high_found", 0) for s in scores)
        total = sum((s.score.metadata or {}).get("high_total", 0) for s in scores)
        return found / total if total else 0.0

    return compute


@scorer(metrics=[mean(), false_positives(), high_severity_recall()])
def review_scorer():
    async def score(state: TaskState, target: Target) -> Score:
        expected = json.loads(target.text)
        findings = _findings(state.output.completion)
        found = [e for e in expected if any(_hit(f, e) for f in findings)]
        noise = [f for f in findings if not any(_hit(f, e) for e in expected)]
        high = [e for e in expected if e["severity"] == "high"]
        return Score(
            value=len(found) / len(expected),
            answer=json.dumps(findings)[:800],
            metadata={
                "false_positives": len(noise),
                "high_total": len(high),
                "high_found": sum(1 for e in high if e in found),
            },
        )

    return score


@task
def review_bench(framework: str | None = None, split: str = "dev") -> Task:
    tasks = load_tasks(framework=framework, split=split)
    return Task(
        dataset=MemoryDataset([_sample(t) for t in tasks], name=f"review-{framework or 'all'}-{split}"),
        solver=[system_message(SYSTEM), generate()],
        scorer=review_scorer(),
    )
