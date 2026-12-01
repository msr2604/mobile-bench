"""Learning loop and product planner, on made-up run cards."""

import tempfile
import unittest
from pathlib import Path

from review_bench.core import lessonfile, runcard, scoring
from review_bench.learn import lessons
from review_bench.learn.observe import observe
from review_bench.product import plan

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
            result("t-life4", [LIFE], [{"category": "lifecycle_concurrency", "file": "Other.kt", "line": 3}]),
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
            ids = {"t-a11y", "t-life", "t-life2", "t-life3", "t-life4"}
            first = lessons.update_store(observe(cards()), ids, root)
            self.assertTrue(first["new"])
            self.assertEqual(first["skipped"], [])
            again = lessons.update_store(observe(cards()), ids, root)
            self.assertEqual((again["new"], again["updated"]), ([], []))
            for lesson in lessonfile.load_all(root):
                self.assertEqual(lessons.lint(lesson, ids), [], lesson.id)
                for tid in ids:
                    self.assertNotIn(tid, lesson.lesson + lesson.why + lesson.how_to_apply)

    def test_bucket_mixups_are_not_always_missed_and_stale_lessons_retire(self):
        rs = [result("t-x", [A11Y], [{"category": "correctness", "file": "Row.kt", "line": 20}])]
        mixed = [runcard.build_card({"model": m}, rs) for m in ("p/a", "p/b")]
        self.assertNotIn("always_missed", {o.kind for o in observe(mixed)})
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lessons.update_store(observe(cards()), set(), root)
            gone = lessons.update_store([], set(), root)
            self.assertTrue(gone["retired"])
            self.assertEqual(lessonfile.load_all(root, "proposed"), [])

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
            "lessons": {"counts": {}, "top": []}, "feedback": [],
        }
        text = plan.make_plan(ev)
        for needle in ("uikit (0)", "could not be parsed", "Packs never run yet: uikit", "lifecycle concurrency", "'learned' variant"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
