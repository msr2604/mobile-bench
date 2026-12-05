"""A contribution bundle: what one user shares with the upstream project.

Contains only: run summaries (scores and counts, no reviewer text, no per-task details),
generic lessons (linted; no evidence field), lesson trial results, and judgments of alarms on
clean tasks (task id, file, line, real/noise, the judge's one-line note). Never code, prompts,
keys, file system paths or anything about the person; the GitHub account that submits it is
the only identity.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from datetime import UTC, datetime

from review_bench.core import __version__, lessonfile, runcard
from review_bench.core.paths import judged_ledger, local_lessons_dir

SCHEMA = "review-bench/bundle@1"
RUN_KEYS = ("run_id", "eval_id", "created", "bench_version", "model", "variant", "repeats", "selection",
            "totals", "per_pack", "per_split", "per_bucket", "partial", "rescored", "resolved_models")
MAX_ISSUE_BODY = 60000  # GitHub limit is 65536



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
        "note": note.replace("`", "'")[:500],  # backticks would close the issue's code fence
        "runs": [{k: c.get(k) for k in RUN_KEYS} for c in cards],
        "lessons": lessons,
        "judgments": judgments,
    }


SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
RATE_KEYS = ("recall", "high_severity_recall", "clean_pass_rate", "bucket_agreement")
COUNT_KEYS = ("tasks", "attempts", "defects", "parse_failures", "clean_tasks")


MAX_JUDGMENTS = 500
TEXT_FIELDS = ("title", "lesson", "why", "how_to_apply", "scope", "status")


def plain(text, limit: int = 200) -> str:
    """Text from a stranger, made safe to print in a log, a PR body or a markdown file: one line, no
    control characters, no backticks (they would close a code span or fence), cut to `limit`."""
    s = "".join(ch if ch.isprintable() else " " for ch in str(text)).replace("`", "'")
    return " ".join(s.split())[:limit]


def _run_problems(r: dict) -> list[str]:
    rid = repr(plain(r.get("run_id"), 80))  # shown in messages that reach the intake log and PR body
    out = []
    if not isinstance(r.get("run_id"), str) or not SAFE_ID.match(r["run_id"]) or ".." in r["run_id"]:
        out.append(f"run {rid}: run_id must be letters, digits, '.', '_' or '-'")
    if not isinstance(r.get("model"), str) or not SAFE_ID.match(r["model"].replace("/", "_")):
        out.append(f"run {rid}: model name has unexpected characters")
    if not isinstance(r.get("selection"), dict):
        out.append(f"run {rid}: selection must be an object")
    for k in ("created", "bench_version", "variant"):  # the leaderboard compares and prints these
        if not isinstance(r.get(k), str) or len(r[k]) > 80:
            out.append(f"run {rid}: {k} must be a short text value")
    rm = r.get("resolved_models")
    if rm is not None and (not isinstance(rm, list) or not all(isinstance(m, str) and SAFE_ID.match(m) for m in rm)):
        out.append(f"run {rid}: resolved_models must be a list of model ids")
    t = r.get("totals")
    if not isinstance(t, dict):
        return out + [f"run {rid}: totals must be an object"]
    for k in ("recall", "false_positives_per_task", "tasks"):
        if k not in t:
            out.append(f"run {rid}: totals.{k} is missing")
    for k in RATE_KEYS:
        v = t.get(k)
        if v is not None and (not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 <= v <= 1):
            out.append(f"run {rid}: totals.{k} must be between 0 and 1")
    for k in COUNT_KEYS + ("false_positives_per_task", "median_review_s"):
        v = t.get(k)
        if v is not None and (not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v < 0):
            out.append(f"run {rid}: totals.{k} must be a non-negative number")
    return out


def problems(bundle: dict) -> list[str]:
    """Everything a bundle must satisfy before anything from it is written. Bundles come from strangers."""
    if not isinstance(bundle, dict):
        return ["a bundle must be a JSON object"]
    out = []
    if bundle.get("schema") != SCHEMA:
        out.append(f"schema must be {SCHEMA}")
    for key in ("runs", "lessons", "judgments"):
        if not isinstance(bundle.get(key, []), list):
            out.append(f"{key} must be a list")
    if out:
        return out
    for r in bundle.get("runs", []):
        out += _run_problems(r) if isinstance(r, dict) else ["each run must be an object"]
    for d in bundle.get("lessons", []):
        if not isinstance(d, dict) or not isinstance(d.get("id"), str) or not SAFE_ID.match(d["id"]) or ".." in d["id"]:
            out.append(f"lesson id {plain(d.get('id') if isinstance(d, dict) else d, 80)!r} must be letters, digits, '.', '_' or '-'")
            continue
        shape = [f"{k} must be text" for k in TEXT_FIELDS if k in d and not isinstance(d[k], str)]
        if not isinstance(d.get("trials", []), list) or not all(isinstance(t, dict) for t in d.get("trials", [])):
            shape.append("trials must be a list of objects")
        splits = d.get("source_splits", [])
        if not isinstance(splits, list) or not all(isinstance(s, str) for s in splits):
            shape.append("source_splits must be a list of names")
        if shape:
            out += [f"lesson {d['id']}: {s}" for s in shape]
            continue
        try:
            lesson = lessonfile.Lesson(**{k: v for k, v in d.items() if k in lessonfile.Lesson.__dataclass_fields__})
        except TypeError as exc:
            out.append(f"lesson {d['id']}: {plain(exc)}")
            continue
        if lesson.scope not in lessonfile.SCOPES:
            out.append(f"lesson {lesson.id}: unknown scope")
        out += [f"lesson {lesson.id}: {p}" for p in lessonfile.lint(lesson)]
    if len(bundle.get("judgments", [])) > MAX_JUDGMENTS:
        out.append(f"at most {MAX_JUDGMENTS} judgments per bundle")
    for j in bundle.get("judgments", []):
        ok = (isinstance(j, dict) and j.get("verdict") in ("real", "noise") and isinstance(j.get("task"), str)
              and isinstance(j.get("file"), str) and isinstance(j.get("line"), int) and not isinstance(j.get("line"), bool)
              and j["line"] > 0)
        if not ok:
            out.append(f"judgment {plain(j.get('task') if isinstance(j, dict) else j, 80)!r}: needs task, file, a positive integer line "
                       "and verdict real|noise")
    return out


def summary(bundle: dict) -> str:
    models = sorted({r["model"] for r in bundle["runs"]})
    trials = sum(len(x.get("trials", [])) for x in bundle["lessons"])
    return (f"{len(bundle['runs'])} run(s) ({', '.join(models) or 'none'}), {len(bundle['lessons'])} lesson(s) "
            f"with {trials} trial(s), {len(bundle['judgments'])} judgment(s), bench {bundle['bench_version']}")


def issue_body(bundle: dict) -> str:
    bundle = {**bundle, "note": str(bundle.get("note") or "").replace("`", "'")}  # a backtick would close the fence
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
    except (json.JSONDecodeError, RecursionError):  # RecursionError: thousands of nested brackets
        return None


def submit(bundle: dict, upstream: str, gh: str | None = None) -> str:
    """Open an issue on the upstream repo with the gh CLI. Returns the issue URL."""
    gh = gh or shutil.which("gh")
    if not gh:
        raise RuntimeError("the GitHub CLI (gh) is not installed; use --out and paste the file into a new issue")
    out = subprocess.run([gh, "issue", "create", "--repo", upstream, "--title", f"Contribution: {summary(bundle)[:120]}",
                          "--label", "contribution", "--body-file", "-"], input=issue_body(bundle), capture_output=True, text=True, check=False)
    if out.returncode != 0:
        # the label may not exist on a fork; retry without it
        out = subprocess.run([gh, "issue", "create", "--repo", upstream, "--title", f"Contribution: {summary(bundle)[:120]}",
                              "--body-file", "-"], input=issue_body(bundle), capture_output=True, text=True, check=False)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:300])
    return out.stdout.strip()
