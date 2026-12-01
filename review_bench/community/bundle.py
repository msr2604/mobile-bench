"""A contribution bundle: what one user shares with the upstream project.

Contains only: run summaries (scores and counts, no reviewer text, no per-task details),
generic lessons (linted; no evidence field), lesson trial results, and judgments of alarms on
clean tasks (task id, file, line, real/noise, the judge's one-line note). Never code, prompts,
keys, file system paths or anything about the person; the GitHub account that submits it is
the only identity.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from review_bench.core import __version__, lessonfile, runcard
from review_bench.core.paths import local_lessons_dir, runs_dir

SCHEMA = "review-bench/bundle@1"
RUN_KEYS = ("run_id", "eval_id", "created", "bench_version", "model", "variant", "repeats", "selection",
            "totals", "per_pack", "per_split", "per_bucket")
MAX_ISSUE_BODY = 60000  # GitHub limit is 65536


def judged_ledger() -> Path:
    return runs_dir() / "adjudication" / "judged.jsonl"


def build(note: str = "", since: str | None = None) -> dict:
    cards = [c for c in runcard.load_cards() if not since or c["created"] >= since]
    lessons = []
    for lesson in lessonfile.load_all(local_lessons_dir()):  # what you learned and tried; shipped lessons are already upstream
        if lesson.status == "rejected" or lessonfile.lint(lesson):
            continue
        d = {k: v for k, v in lesson.__dict__.items() if k not in ("evidence", "reporters")}
        lessons.append(d)
    judgments = []
    ledger = judged_ledger()
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                judgments.append({k: j.get(k) for k in ("task", "file", "line", "verdict", "severity", "category", "note", "judge", "date")})
    return {
        "schema": SCHEMA,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "bench_version": __version__,
        "note": note[:500],
        "runs": [{k: c.get(k) for k in RUN_KEYS} for c in cards],
        "lessons": lessons,
        "judgments": judgments,
    }


def problems(bundle: dict) -> list[str]:
    out = []
    if bundle.get("schema") != SCHEMA:
        out.append(f"schema must be {SCHEMA}")
    for r in bundle.get("runs", []):
        if not r.get("run_id") or not isinstance(r.get("totals"), dict) or not r.get("model"):
            out.append(f"run {r.get('run_id')}: needs run_id, model and totals")
    for d in bundle.get("lessons", []):
        try:
            lesson = lessonfile.Lesson(**{k: v for k, v in d.items() if k in lessonfile.Lesson.__dataclass_fields__})
        except TypeError as exc:
            out.append(f"lesson {d.get('id')}: {exc}")
            continue
        if lesson.scope not in lessonfile.SCOPES:
            out.append(f"lesson {lesson.id}: unknown scope")
        out += [f"lesson {lesson.id}: {p}" for p in lessonfile.lint(lesson)]
    for j in bundle.get("judgments", []):
        if j.get("verdict") not in ("real", "noise") or not j.get("task"):
            out.append(f"judgment {j.get('task')}: needs task and verdict real|noise")
    return out


def summary(bundle: dict) -> str:
    models = sorted({r["model"] for r in bundle["runs"]})
    trials = sum(len(x.get("trials", [])) for x in bundle["lessons"])
    return (f"{len(bundle['runs'])} run(s) ({', '.join(models) or 'none'}), {len(bundle['lessons'])} lesson(s) "
            f"with {trials} trial(s), {len(bundle['judgments'])} judgment(s), bench {bundle['bench_version']}")


def issue_body(bundle: dict) -> str:
    body = (f"Contribution from `review-bench share`: {summary(bundle)}.\n\n"
            + (f"Note: {bundle['note']}\n\n" if bundle.get("note") else "")
            + "The maintainers' weekly intake merges this into the leaderboard and shared lessons.\n\n"
            + "```json review-bench-bundle\n" + json.dumps(bundle, separators=(",", ":")) + "\n```\n")
    if len(body) > MAX_ISSUE_BODY:
        raise ValueError("bundle too large for one issue; share fewer runs with --since")
    return body


def parse_issue_body(body: str) -> dict | None:
    marker = "```json review-bench-bundle"
    if marker not in body:
        return None
    raw = body.split(marker, 1)[1].split("```", 1)[0]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def submit(bundle: dict, upstream: str, gh: str | None = None) -> str:
    """Open an issue on the upstream repo with the gh CLI. Returns the issue URL."""
    gh = gh or shutil.which("gh")
    if not gh:
        raise RuntimeError("the GitHub CLI (gh) is not installed; use --out and paste the file into a new issue")
    out = subprocess.run([gh, "issue", "create", "--repo", upstream, "--title", f"Contribution: {summary(bundle)[:120]}",
                          "--label", "contribution", "--body-file", "-"], input=issue_body(bundle), capture_output=True, text=True)
    if out.returncode != 0:
        # the label may not exist on a fork; retry without it
        out = subprocess.run([gh, "issue", "create", "--repo", upstream, "--title", f"Contribution: {summary(bundle)[:120]}",
                              "--body-file", "-"], input=issue_body(bundle), capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:300])
    return out.stdout.strip()
