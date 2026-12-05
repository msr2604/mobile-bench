"""Inspect AI task.

    inspect eval review_bench/runner/inspect_task.py --model <model>
    inspect eval review_bench/runner/inspect_task.py -T packs=compose,swiftui -T split=dev --model <model>
    inspect eval review_bench/runner/inspect_task.py -T platform=ios --model <model>
"""

from __future__ import annotations

import json

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageUser, ModelOutput
from inspect_ai.scorer import Metric, SampleScore, Score, Target, metric, scorer
from inspect_ai.solver import Generate, TaskState, generate, solver

from review_bench.core import __version__, lessonfile, prompt, scoring
from review_bench.core.packs import load_packs
from review_bench.core.tasks import load_tasks
from review_bench.runner import antigravity, claude_code  # noqa: F401  registers the antigravity/ and claudecode/ providers
from review_bench.runner.context import CONTEXT_NOTE, snapshot


def _split_arg(value: str | list[str] | None) -> list[str] | None:
    if value is None or isinstance(value, list):
        return value
    return [v.strip() for v in value.split(",") if v.strip()]


def _sample(t: dict, system: str, packs: dict, context: str = "diff") -> Sample:
    defects = t["expected"]["defects"]
    user = prompt.task_prompt(t, packs[t["_pack"]]) + (CONTEXT_NOTE if context == "repo" else "")
    return Sample(
        id=t["id"],
        input=[ChatMessageSystem(content=system), ChatMessageUser(content=user)],
        target=json.dumps({"defects": defects, "also_valid": t["expected"].get("also_valid", [])}),
        metadata={
            "pack": t["_pack"],
            "split": t["split"],
            "origin": t["origin"],
            "expected_buckets": [d["category"] for d in defects],
            "expected_severities": [d["severity"] for d in defects],
            **({"snapshot": str(snapshot(t))} if context == "repo" else {}),
        },
    )


@metric
def recall() -> Metric:
    """Pooled over defects, so a task with three defects weighs three times a task with one."""
    def compute(scores: list[SampleScore]) -> float:
        found = sum(len((s.score.metadata or {}).get("found", [])) for s in scores)
        total = sum(len((s.score.metadata or {}).get("found", [])) + len((s.score.metadata or {}).get("missed", []))
                    for s in scores)
        return found / total if total else 0.0

    return compute


@metric
def clean_pass() -> Metric:
    def compute(scores: list[SampleScore]) -> float:
        clean = [(s.score.metadata or {}).get("clean_pass") for s in scores]
        clean = [c for c in clean if c is not None]
        return sum(clean) / len(clean) if clean else 0.0

    return compute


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


@metric
def bucket_agreement() -> Metric:
    def compute(scores: list[SampleScore]) -> float:
        agreed = sum(len((s.score.metadata or {}).get("bucket_agreed", [])) for s in scores)
        found = sum(len((s.score.metadata or {}).get("found", [])) for s in scores)
        return agreed / found if found else 0.0

    return compute


@scorer(metrics=[recall(), clean_pass(), false_positives(), high_severity_recall(), bucket_agreement()])
def review_scorer():
    async def run(state: TaskState, target: Target) -> Score:
        key = json.loads(target.text)
        findings, ok = scoring.parse_findings(state.output.completion)
        result = scoring.score(key["defects"], findings, ok, also_valid=key["also_valid"])
        value = result["recall"] if key["defects"] else float(result["clean_pass"])
        return Score(value=value, answer=json.dumps(findings)[:800], metadata=result)

    return run


@solver
def context_review():
    """Repo-context review through the Claude Code CLI: read-only file tools inside the snapshot folder."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        model = str(state.model)
        if not model.startswith("claudecode/"):
            raise ValueError("repo-context mode currently supports claudecode/<model> only")
        system = "\n\n".join(m.text for m in state.messages if m.role == "system")
        user = "\n\n".join(m.text for m in state.messages if m.role != "system")
        data = await claude_code.run_cli(model.split("/", 1)[1], system, user, cwd=state.metadata["snapshot"],
                                         flags=claude_code.CONTEXT_FLAGS)
        state.output = ModelOutput.from_content(model=model, content=data.get("result") or "")
        state.output.usage = claude_code.usage_of(data)
        state.output.metadata = {"resolved_models": claude_code.resolved_models(data)}
        state.metadata["turns"] = data.get("num_turns")
        return state

    return solve


@task
def review_bench(
    packs: str | None = None,
    platform: str | None = None,
    split: str = "dev",
    buckets: str | None = None,
    lessons: bool = False,
    context: str = "diff",
    ids: str | None = None,
    lesson_ids: str | None = None,
    exclude_licenses: str | None = None,
) -> Task:
    """packs: comma list of pack ids (default all). platform: android or ios.
    buckets: comma list of buckets. lessons: add accepted reviewer lessons ('learned' variant)."""
    all_packs = load_packs()
    if context not in ("diff", "full", "repo"):
        raise ValueError("context must be 'diff', 'full' or 'repo'")
    tasks = load_tasks(packs=_split_arg(packs), platform=platform, split=split, buckets=_split_arg(buckets), context=context,
                       ids=_split_arg(ids), exclude_licenses=_split_arg(exclude_licenses))
    if context == "repo":
        tasks = [t for t in tasks if t["origin"] == "mined"]  # seeded tasks have no repository
    if not tasks:
        raise ValueError("no tasks match this selection")
    tips = lessonfile.reviewer_tips() if lessons else []
    if lesson_ids:  # lesson trials: add specific (possibly proposed) reviewer lessons
        wanted = set(_split_arg(lesson_ids))
        tips += [lsn.lesson for lsn in lessonfile.load_merged() if lsn.id in wanted and lsn.lesson not in tips]
    system = prompt.system_prompt(tips or None)
    name = f"review-{packs or 'all'}-{platform or 'any'}-{split}" + ("-learned" if lessons else "") + ("" if context == "diff" else f"-{context}")
    return Task(
        dataset=MemoryDataset([_sample(t, system, all_packs, context) for t in tasks], name=name.replace(",", "+")),
        solver=[context_review()] if context == "repo" else [generate()],
        scorer=review_scorer(),
        metadata={"variant": "learned" if (lessons or lesson_ids) else "base", "packs": packs, "platform": platform, "split": split,
                  "buckets": buckets, "context": context, "bench_version": __version__},
    )
