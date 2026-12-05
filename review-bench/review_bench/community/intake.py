"""Merge contribution bundles from all users (maintainer side; run weekly by a GitHub Action).

- runs      -> leaderboard/submissions/<run_id>.json (deduplicated), then leaderboard.build()
- lessons   -> lessons/: new ones arrive as proposed; known ones gain reporters, `seen` and trials.
               A reviewer lesson whose trials helped for at least ACCEPT_REPORTERS different people, and
               hurt for nobody, is accepted for everyone. Other scopes always wait for a maintainer.
- judgments -> community/judgments.jsonl (one vote per person per spot). Spots that at least
               ACCEPT_REPORTERS people judged real are listed in community/also_valid_candidates.md
               for a maintainer to add to the answer key in a pull request.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from review_bench.core.diffs import changed_files
from review_bench.community.bundle import RUN_KEYS, parse_issue_body, plain, problems
from review_bench.core import lessonfile
from review_bench.core.paths import community_dir, leaderboard_dir
from review_bench.core.scoring import SPOT_LINES
from review_bench.core.tasks import load_tasks

ACCEPT_REPORTERS = 2


def submissions_dir() -> Path:
    return leaderboard_dir() / "submissions"


def merge(bundle: dict, reporter: str, source: str = "") -> dict:
    """Merge one bundle. Returns counts. Raises ValueError if the bundle is invalid."""
    bad = problems(bundle)
    if bad:  # stop here: nothing below may run on a bundle of the wrong shape
        raise ValueError("; ".join(bad[:5]))
    bundle = {**bundle, **{k: bundle.get(k, []) for k in ("runs", "lessons", "judgments")}}
    tasks = {t["id"]: t for t in load_tasks()}
    for d in bundle["lessons"]:  # also reject lessons that name a task
        fields = {k: v for k, v in d.items() if k in lessonfile.Lesson.__dataclass_fields__}
        bad += [f"lesson {d['id']}: {p}" for p in lessonfile.lint(lessonfile.Lesson(**fields), set(tasks))]
    for j in bundle["judgments"]:  # a judgment must point at a changed file of a real clean task
        t = tasks.get(j["task"])
        if not t or not t["expected"].get("clean") or j["file"] not in changed_files(t["input"]["diff"]):
            bad.append(f"judgment {plain(j['task'], 80)!r}: not a changed file of a clean task")
    if bad:
        raise ValueError("; ".join(bad[:5]))
    counts = {"runs": 0, "lessons_new": 0, "lessons_updated": 0, "judgments": 0}

    submissions_dir().mkdir(parents=True, exist_ok=True)
    for run in bundle["runs"]:
        path = submissions_dir() / f"{run['run_id']}.json"
        if path.exists():
            continue
        kept = {k: run.get(k) for k in RUN_KEYS}  # unknown keys from a stranger's bundle are dropped
        path.write_text(json.dumps({**kept, "submitted_by": reporter, "source": source}, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        counts["runs"] += 1

    existing = {x.id: x for x in lessonfile.load_all()}
    for d in bundle["lessons"]:
        fields = {k: v for k, v in d.items() if k in lessonfile.Lesson.__dataclass_fields__}
        trials = [{**t, "reporter": reporter} for t in fields.pop("trials", [])]
        old = existing.get(fields["id"])
        if old is None:
            lesson = lessonfile.Lesson(**{**fields, "status": "proposed", "evidence": [], "reporters": [reporter], "trials": trials,
                                          "seen": 1})
            lessonfile.save(lesson)
            existing[lesson.id] = lesson
            counts["lessons_new"] += 1
            continue
        if reporter not in old.reporters:
            old.reporters.append(reporter)
            old.seen += 1  # one per person; a sender's own count is not trusted
        known = {(t.get("reporter"), t.get("base_run"), t.get("learned_run")) for t in old.trials}
        old.trials += [t for t in trials if (t.get("reporter"), t.get("base_run"), t.get("learned_run")) not in known]
        old.source_splits = sorted(set(old.source_splits) | set(fields.get("source_splits", [])))
        lessonfile.save(old)
        counts["lessons_updated"] += 1

    community_dir().mkdir(parents=True, exist_ok=True)
    ledger = community_dir() / "judgments.jsonl"
    seen = set()
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                seen.add((j["reporter"], j["task"], j["file"], j["line"] // SPOT_LINES))
    with ledger.open("a", encoding="utf-8") as f:
        for j in bundle["judgments"]:
            key = (reporter, j["task"], j["file"], int(j["line"]) // SPOT_LINES)
            if key in seen:
                continue
            seen.add(key)
            kept = {k: j.get(k) for k in ("task", "file", "line", "verdict", "severity", "category", "judge", "date")}
            f.write(json.dumps({**kept, "note": plain(j.get("note") or "", 300), "reporter": reporter}) + "\n")
            counts["judgments"] += 1
    return counts


def promote() -> dict:
    """Apply the cross-user rules: accept helpful reviewer lessons; list real-by-consensus spots."""
    accepted = []
    for lesson in lessonfile.load_all(status="proposed"):
        if lesson.scope != "reviewer" or not set(lesson.source_splits) <= {"dev"}:
            continue
        helped = {t.get("reporter") for t in lesson.trials if t.get("outcome") == "helps"}
        hurt = {t.get("reporter") for t in lesson.trials if t.get("outcome") == "hurts"}
        if len(helped) >= ACCEPT_REPORTERS and not hurt:
            lesson.status = "accepted"
            lessonfile.save(lesson)
            accepted.append(lesson.id)

    votes: dict[tuple, dict] = defaultdict(lambda: {"real": set(), "noise": set(), "notes": []})
    ledger = community_dir() / "judgments.jsonl"
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                v = votes[(j["task"], j["file"], int(j["line"]) // SPOT_LINES)]
                v[j["verdict"]].add(j["reporter"])
                v["notes"].append(j.get("note") or "")
                v["line"] = j["line"]
    candidates = [(k, v) for k, v in votes.items() if len(v["real"]) >= ACCEPT_REPORTERS and len(v["real"]) > len(v["noise"])]
    lines = ["# also_valid candidates", "",
             f"Alarms on clean tasks that at least {ACCEPT_REPORTERS} people's judges called real. A maintainer checks each one and",
             "adds it to the task's `expected.also_valid` in a pull request (keys never change automatically).", ""]
    lines += [f"- `{plain(task, 120)}` `{plain(file, 200)}` line {int(v['line'])}: {len(v['real'])} real vs {len(v['noise'])} noise. "
              f"`{plain(v['notes'][0], 300)}`" for (task, file, _), v in candidates] or ["None yet."]
    (community_dir() / "also_valid_candidates.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"lessons_accepted": accepted, "also_valid_candidates": len(candidates)}


def open_issues(repo: str) -> list[dict]:
    """Open issues on `repo` that contain a bundle, via the gh CLI."""
    import shutil
    import subprocess

    out = subprocess.run([shutil.which("gh") or "gh", "issue", "list", "--repo", repo, "--state", "open",
                          "--search", "review-bench-bundle in:body", "--json", "number,author,body", "--limit", "100"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def close_issue(repo: str, number: int, counts: dict) -> None:
    import shutil
    import subprocess

    subprocess.run([shutil.which("gh") or "gh", "issue", "close", str(number), "--repo", repo, "--comment",
                    f"Merged by the weekly intake: {counts}. Thank you!"], check=False)


def from_issue(issue: dict) -> tuple[dict | None, str]:
    """(bundle, reporter) from a GitHub issue as returned by `gh issue list --json number,author,body`."""
    return parse_issue_body(issue.get("body") or ""), (issue.get("author") or {}).get("login", "unknown")
