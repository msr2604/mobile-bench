"""Learning loop, product planner, maintainer report and usage pings, on made-up run cards."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from review_bench.core import lessonfile, runcard, scoring
from review_bench.learn import lessons
from review_bench.learn.observe import observe
from review_bench.maintainer import report
from review_bench.product import plan
from review_bench.usage import ping

A11Y = {"category": "accessibility", "tags": ["missing_label"], "file": "Row.kt", "line": 20, "severity": "high"}
LIFE = {"category": "lifecycle_concurrency", "tags": ["lifecycle_leak"], "file": "Screen.kt", "line": 10, "severity": "medium"}


def result(task_id, expected, findings, parsed=True, split="dev"):
    return {"task_id": task_id, "pack": "compose", "split": split, "origin": "seeded",
            "expected_buckets": [e["category"] for e in expected], "expected_severities": [e["severity"] for e in expected],
            **scoring.score(expected, findings, parsed)}


def cards():
    out = []
    for model in ("p/model-a", "p/model-b"):
        rs = [
            result("t-a11y", [A11Y], [{"category": "accessibility", "file": "Row.kt", "line": 26}]),  # line_off
            result("t-life", [LIFE], [{"category": "correctness", "file": "Screen.kt", "line": 10}]),  # wrong_bucket
            result("t-life2", [LIFE], []),
            result("t-life3", [LIFE], [], parsed=False),
        ]
        out.append(runcard.build_card({"model": model}, rs))
    return out


class Loop(unittest.TestCase):
    def test_observations(self):
        kinds = {o.kind for o in observe(cards())}
        self.assertEqual(kinds, {"parse_failures", "line_off", "wrong_bucket", "always_missed", "noisy_bucket", "weak_bucket"})

    def test_lessons_are_generic_and_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ids = {"t-a11y", "t-life", "t-life2", "t-life3"}
            first = lessons.update_store(observe(cards()), ids, root)
            self.assertTrue(first["new"])
            self.assertEqual(first["skipped"], [])
            again = lessons.update_store(observe(cards()), ids, root)
            self.assertEqual((again["new"], again["updated"]), ([], []))
            for lesson in lessonfile.load_all(root):
                self.assertEqual(lessons.lint(lesson, ids), [], lesson.id)
                for tid in ids:
                    self.assertNotIn(tid, lesson.lesson + lesson.why + lesson.how_to_apply)

    def test_lint_rejects_specifics(self):
        bad = lessonfile.Lesson(id="x", title="t", scope="authoring",
                                lesson="In app/src/Row.kt on line 20, model gpt missed the label of t-a11y.")
        problems = lessons.lint(bad, {"t-a11y"})
        self.assertTrue(any("file path" in p for p in problems))
        self.assertTrue(any("model name" in p for p in problems))
        self.assertTrue(any("task id" in p for p in problems))

    def test_reviewer_lessons_need_dev_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lessonfile.save(lessonfile.Lesson(id="r", title="t", scope="reviewer", lesson="x" * 50, source_splits=["test"]), root)
            with self.assertRaises(ValueError):
                lessons.set_status("r", "accepted", root)

    def test_rejected_lessons_stay_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lessons.update_store(observe(cards()), set(), root)
            lessons.set_status("tooling-parse-failures", "rejected", root)
            lessons.update_store(observe(cards()), set(), root)
            statuses = {lsn.id: lsn.status for lsn in lessonfile.load_all(root)}
            self.assertEqual(statuses["tooling-parse-failures"], "rejected")

    def test_plan_rules(self):
        ev = {
            "coverage": {"tasks": 4, "per_pack": {"compose": 4, "uikit": 0}, "target_per_pack": 50,
                         "label_status": {"draft": 4}, "origin": {"seeded": 4}, "empty_cells": 10, "thin_cells": 16, "total_cells": 16},
            "usage": {"runs": 2, "runs_per_pack": {"compose": 2}, "runs_per_model": {"a": 1, "b": 1}, "variants": {"base": 2}, "splits": {}},
            "quality": {"bucket_recall": {"lifecycle_concurrency": 0.0}, "parse_failure_rate": 0.25, "latest_per_model": {}},
            "lessons": {"counts": {}, "top": []}, "feedback": [], "adoption": None,
        }
        text = plan.make_plan(ev)
        for needle in ("uikit (0)", "could not be parsed", "Packs never run yet: uikit", "lifecycle concurrency", "'learned' variant"):
            self.assertIn(needle, text)


class Maintainer(unittest.TestCase):
    def test_report_dedupes_traffic_days(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "snapshots").mkdir()
            day = lambda ts, n: {"timestamp": f"{ts}T00:00:00Z", "count": n, "uniques": 1}  # noqa: E731
            for name, days, stars in (("2026-12-01", [day("2026-11-30", 5), day("2026-12-01", 3)], 1),
                                      ("2026-12-02", [day("2026-12-01", 3), day("2026-12-02", 4)], 4)):
                snap = {"summary": {"stars": stars}, "errors": {},
                        "sources": {"github": {"views": {"daily": days}, "clones": {"daily": []}, "referrers": []}}}
                (root / "snapshots" / f"{name}.json").write_text(json.dumps(snap))
            text = report.build(root).read_text()
            self.assertIn("Views: 12", text)
            self.assertIn("| stars | 4 | 1 |", text)
            self.assertTrue((root / "adopters.md").exists())


class Usage(unittest.TestCase):
    def test_off_by_default_and_do_not_track(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": d}):
            self.assertFalse(ping.active())
            ping.set_enabled(True, "https://example.invalid/ping")
            self.assertTrue(ping.active())
            with mock.patch.dict(os.environ, {"DO_NOT_TRACK": "1"}):
                self.assertFalse(ping.active())
            event = ping.build_event("0.2.0", "run", True, ["compose"], "anthropic", 5, 1.0)
            self.assertEqual(set(event), {"v", "install_id", "version", "command", "ok", "packs", "model_provider",
                                          "tasks", "duration_s", "python", "os"})


if __name__ == "__main__":
    unittest.main()
