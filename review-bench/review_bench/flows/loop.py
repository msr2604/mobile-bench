"""The feedback loop.

After every run (automatic):
  1. learn     - refresh proposed lessons from all run cards (free).
  2. judge     - if a judge model is set, judge new alarms on clean tasks (real or noise).
  3. share     - suggest `review-bench share` so results, lessons and judgments reach everyone.

On demand (`review-bench trial`):
  4. trial     - try a proposed reviewer lesson on the dev split (base vs with-lesson, same model,
                 same repeats). Keep it only if it measurably helps; reject it if it hurts.

Across users (`review-bench intake`, run weekly by the maintainer's GitHub Action):
  shared trials, lessons and judgments from every user are merged; a reviewer lesson that helped for
  at least two people is accepted for everyone in the next release (see community/intake.py).

Answer keys and scoring never change automatically: those go through a maintainer's pull request.
"""

from __future__ import annotations

import json
from datetime import date

from review_bench.core import config, lessonfile, runcard
from review_bench.core.paths import judged_ledger, local_lessons_dir
from review_bench.core.scoring import spot_key
from review_bench.core.tasks import load_tasks
from review_bench.learn.lessons import update_store
from review_bench.learn.observe import observe

# Trial decision thresholds (dev split, same model, same repeats).
HELPS_RECALL = 0.02  # recall up by at least 2 points, without more noise...
HELPS_NOISE_CUT = 0.10  # ...or false alarms per task down by 0.1, without losing any recall
HURTS_RECALL = -0.02
HURTS_NOISE = 0.10
TOLERANCE_NOISE = 0.05


def _spot_key(spot: dict) -> str:
    return spot_key(spot["task"], spot["file"], spot["line"])


def judge_new_alarms(log_path: str, judge_model: str) -> dict:
    """Judge alarms from one run that no earlier judgment covers. Results are appended to the ledger."""
    import asyncio

    from review_bench.label import adjudicate

    ledger = judged_ledger()
    known = set()
    if ledger.exists():
        known = {json.loads(line)["key"] for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()}
    spots = [s for s in adjudicate.collect([log_path]) if _spot_key(s) not in known]
    if not spots:
        return {"new_spots": 0, "real": 0}
    judged = asyncio.run(adjudicate.judge_all(judge_model, spots))
    record_judgments(judged)
    return {"new_spots": len(spots), "real": sum(1 for j in judged if j["verdict"] == "real")}


def record_judgments(judged: list[dict]) -> int:
    """Append real/noise judgments to the local ledger that `share` sends. Skips spots already there."""
    ledger = judged_ledger()
    known = set()
    if ledger.exists():
        known = {json.loads(line)["key"] for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()}
    ledger.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with ledger.open("a", encoding="utf-8") as f:
        for j in judged:
            if j["verdict"] in ("real", "noise") and _spot_key(j) not in known:
                known.add(_spot_key(j))
                f.write(json.dumps({"key": _spot_key(j), "task": j["task"], "file": j["file"], "line": j["line"],
                                    "verdict": j["verdict"], "severity": j.get("severity"), "category": j.get("category"),
                                    "note": j.get("note"), "judge": j["judge"], "date": date.today().isoformat()}) + "\n")
                n += 1
    return n


def after_run(card: dict, log_path: str | None, cfg: dict | None = None, learn: bool = True) -> list[str]:
    """Everything that happens automatically after a run. Returns lines to print."""
    cfg = cfg or config.load()
    out = []
    if learn and cfg["loop"]["auto_learn"]:
        task_ids = {t["id"] for t in load_tasks()}
        s = update_store(observe(runcard.load_cards()), task_ids)
        out.append(f"Lessons: {len(s['new'])} new, {len(s['updated'])} updated, {len(s['retired'])} retired"
                   + (" (see `review-bench lessons list`)" if s["new"] else ""))
    judge = cfg["loop"]["judge_model"]
    if log_path and judge and cfg["loop"]["auto_judge"] and card["totals"].get("clean_tasks"):
        r = judge_new_alarms(log_path, judge)
        out.append(f"Judged {r['new_spots']} new alarm spot(s) on clean tasks: {r['real']} real. "
                   "Real ones are shared as evidence; keys change only upstream.")
    if cfg["community"]["share"] == "ask":
        out.append("Share these results and lessons with everyone: `review-bench share` (shows exactly what is sent).")
    return out


def decide(base: dict, learned: dict) -> tuple[str, dict]:
    """helps | hurts | no_effect, from two run cards' totals on the same tasks."""
    d_recall = round(learned["recall"] - base["recall"], 4)
    d_noise = round(learned["false_positives_per_task"] - base["false_positives_per_task"], 4)
    deltas = {"recall": d_recall, "noise_per_task": d_noise}
    if d_recall <= HURTS_RECALL or d_noise >= HURTS_NOISE:
        return "hurts", deltas
    if (d_recall >= HELPS_RECALL and d_noise <= TOLERANCE_NOISE) or (d_noise <= -HELPS_NOISE_CUT and d_recall >= 0):
        return "helps", deltas
    return "no_effect", deltas


def trial(lesson_id: str, model: str, repeats: int = 3, run_fn=None, base: dict | None = None) -> dict:
    """Try one proposed reviewer lesson on the dev split; record the result in the lesson file.

    The learned arm adds only this lesson, so other accepted lessons cannot take its credit. Pass
    `base` (a dev-split base run card with the same model and repeats) to reuse it across trials."""
    if run_fn is None:
        from review_bench.runner.run import run as run_fn
    lesson = next((x for x in lessonfile.load_merged() if x.id == lesson_id), None)
    if lesson is None:
        raise KeyError(lesson_id)
    if lesson.scope != "reviewer":
        raise ValueError("only reviewer lessons can be tried out; authoring, scoring and tooling lessons go to a maintainer")
    if not set(lesson.source_splits) <= {"dev"}:
        raise ValueError("reviewer lessons must come from dev-split evidence")
    if base is None:
        base, _ = run_fn(model, split="dev", repeats=repeats)
    learned, _ = run_fn(model, split="dev", repeats=repeats, lesson_ids=lesson_id)
    outcome, deltas = decide(base["totals"], learned["totals"])
    record = {"date": date.today().isoformat(), "model": model, "repeats": repeats, "bench_version": base["bench_version"],
              "tasks": base["totals"]["tasks"], "outcome": outcome, "deltas": deltas,
              "base_run": base["run_id"], "learned_run": learned["run_id"], "reporter": "local"}
    lesson.trials.append(record)
    if "local" not in lesson.reporters:
        lesson.reporters.append("local")
    if outcome == "helps" and lesson.status == "proposed":
        lesson.status = "accepted"  # reviewer lessons only change the separately reported 'learned' variant
    lessonfile.save(lesson, local_lessons_dir())  # trials are local until shared
    return record
