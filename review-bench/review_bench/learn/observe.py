"""Find patterns across run cards. Deterministic: same cards in, same observations out."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

MIN_REPEAT = 2  # a pattern must show up at least this often to become a lesson
WEAK_RECALL = 0.34
MIN_BUCKET_DEFECTS = 3
NOISY_FP_PER_TASK = 0.25  # findings outside the answer key, per dev task, in one bucket


def _slug(word) -> str:
    """A reviewer's own category word, reduced to a plain slug before it goes into a lesson id (a file name)."""
    return re.sub(r"[^a-z0-9_]+", "-", str(word).lower()).strip("-")[:40] or "other"


@dataclass
class Observation:
    kind: str  # parse_failures | line_off | wrong_bucket | always_missed | noisy_bucket | weak_bucket
    key: str  # stable id for this pattern; one lesson per key
    scope: str
    count: int
    splits: set[str] = field(default_factory=set)
    evidence: list[str] = field(default_factory=list)
    facts: dict = field(default_factory=dict)


def observe(cards: list[dict]) -> list[Observation]:
    obs: list[Observation] = []
    results = [(c, r) for c in cards for r in c.get("results", [])]

    # 1. replies that could not be parsed
    failed = [(c, r) for c, r in results if r.get("parsed_ok") is False]
    if len(failed) >= MIN_REPEAT:
        obs.append(Observation(
            "parse_failures", "tooling-parse-failures", "tooling", len(failed),
            {r["split"] for _, r in failed}, sorted({c["run_id"] for c, _ in failed}),
            {"rate": round(len(failed) / max(len(results), 1), 3)},
        ))

    # 2 + 3. near misses: line just outside tolerance, or right line with another bucket
    line_off: dict[str, list] = defaultdict(list)
    wrong: dict[tuple[str, str], list] = defaultdict(list)
    for c, r in results:
        for n in r.get("near_misses") or []:
            if n["kind"] == "line_off":
                line_off[n["expected_bucket"]].append((c, r, n))
        for n in r.get("bucket_mismatches") or []:  # found at the right line, filed under another bucket
            wrong[(n["expected_bucket"], str(n["given_bucket"]))].append((c, r, n))
    for bucket, hits in line_off.items():
        if len(hits) >= MIN_REPEAT:
            deltas = [n["delta"] for _, _, n in hits]
            obs.append(Observation(
                "line_off", f"scoring-line-off-{bucket}", "scoring", len(hits),
                {r["split"] for _, r, _ in hits}, sorted({f"{c['run_id']}:{r['task_id']}" for c, r, _ in hits}),
                {"bucket": bucket, "median_delta": sorted(deltas)[len(deltas) // 2], "before": sum(d < 0 for d in deltas)},
            ))
    for (exp, given), hits in wrong.items():
        if len(hits) >= MIN_REPEAT:
            obs.append(Observation(
                "wrong_bucket", f"authoring-bucket-boundary-{exp}-vs-{_slug(given)}", "authoring", len(hits),
                {r["split"] for _, r, _ in hits}, sorted({f"{c['run_id']}:{r['task_id']}" for c, r, _ in hits}),
                {"expected": exp, "given": given},
            ))

    # 4. tasks every run missed completely, across at least two models
    by_task: dict[str, list] = defaultdict(list)
    for c, r in results:
        by_task[r["task_id"]].append((c, r))
    hard = []
    for task_id, runs in by_task.items():
        models = {c.get("model") for c, _ in runs}
        if not runs[0][1].get("expected_buckets"):
            continue  # clean task: nothing to find
        missed_everywhere = all(not r.get("found") and r.get("parsed_ok") for _, r in runs)
        if len(models) >= 2 and missed_everywhere:
            hard.append((task_id, runs))
    if len(hard) >= 1:
        obs.append(Observation(
            "always_missed", "authoring-always-missed", "authoring", len(hard),
            {r["split"] for _, runs in hard for _, r in runs}, sorted(t for t, _ in hard),
            {"tasks": len(hard)},
        ))

    # 5 + 6. reviewer habits, from dev-split results only (never learn the reviewer from test answers)
    dev = [(c, r) for c, r in results if r.get("split") == "dev" and r.get("parsed_ok")]
    if dev:
        fp = Counter(b for _, r in dev for b in r.get("false_positive_buckets") or [])
        for bucket, n in fp.items():
            slug = _slug(bucket)
            per_task = n / len(dev)
            if n >= MIN_REPEAT and per_task >= NOISY_FP_PER_TASK:
                obs.append(Observation(
                    "noisy_bucket", f"reviewer-noise-{slug}", "reviewer", n, {"dev"},
                    sorted({c["run_id"] for c, _ in dev}), {"bucket": bucket, "per_task": round(per_task, 2)},
                ))
        found, total = Counter(), Counter()
        for _, r in dev:
            for i, b in enumerate(r["expected_buckets"]):
                total[b] += 1
                found[b] += 1 if i in (r.get("found") or []) else 0
        for bucket, n in total.items():
            recall = found[bucket] / n
            if n >= MIN_BUCKET_DEFECTS and recall < WEAK_RECALL:
                obs.append(Observation(
                    "weak_bucket", f"reviewer-weak-{bucket}", "reviewer", n, {"dev"},
                    sorted({c["run_id"] for c, _ in dev}), {"bucket": bucket, "recall": round(recall, 2)},
                ))
    return obs
