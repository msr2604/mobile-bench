import json
import tempfile
import unittest
from pathlib import Path

from impl_bench.core import prompt, results, runcard, scoring, tasks

JUNIT = """<testsuites>
  <testcase name="adds" classname="test"/>
  <testsuite name="label">
    <testcase name="fails" classname="label"><failure message="1 == 2"/></testcase>
    <testcase name="skips" classname="label"><skipped/></testcase>
    <testcase name="works" classname="label"/>
  </testsuite>
</testsuites>"""


def task(**over):
    t = json.loads((Path(tasks.paths.TASKS_DIR) / "demo.jsonl").read_text().splitlines()[0])
    t["_file"] = "demo.jsonl"
    t.update(over)
    return t


class Tasks(unittest.TestCase):
    def test_shipped_tasks_are_valid(self):
        loaded, problems = tasks.validate_all()
        self.assertTrue(loaded)
        self.assertEqual(problems, [])

    def test_demo_tasks_stay_out_of_normal_runs(self):
        self.assertFalse([t for t in tasks.load_tasks() if t["split"] == "demo"])
        self.assertTrue(tasks.load_tasks(split="demo"))

    def test_validator_catches_real_mistakes(self):
        t = task(framework="swiftui", split="test", _file="swiftui.jsonl")
        t["source"] = {**t["source"], "repo": "owner/app", "base_commit": "main"}
        t["expected"] = {**t["expected"], "pass_to_pass": t["expected"]["fail_to_pass"][:1]}
        problems = " | ".join(tasks.validate(t, {"node"}))
        for expected in ("not valid for swiftui", "base_commit is not a commit sha", "both fail_to_pass and pass_to_pass"):
            self.assertIn(expected, problems)
        t = task(split="dev", labels={"created_by": "x"})
        self.assertIn("demo split is only", " ".join(tasks.validate(t)))
        t = task(framework="react_native", split="test", _file="react_native.jsonl", labels={"created_by": "x"})
        t["source"] = {**t["source"], "repo": "owner/app", "base_commit": "a" * 40, "gold_commit": "b" * 40}
        self.assertEqual(tasks.validate(t), ["test and heldout tasks must be verified on every platform they list"])

    def test_pass_to_pass_needs_a_report(self):
        t = task()
        t["env"] = {"toolchain": "node", "commands": {"host": {"test": "node --test"}}}
        self.assertIn("needs a JUnit report", " ".join(tasks.validate(t)))


class Results(unittest.TestCase):
    def test_matching_by_full_name_bare_name_and_class(self):
        cases = results.parse(JUNIT)
        self.assertTrue(results.outcome("test.adds", cases))
        self.assertTrue(results.outcome("works", cases))
        self.assertFalse(results.outcome("label.fails", cases))
        self.assertFalse(results.outcome("label.skips", cases), "a skipped test has not passed")
        self.assertFalse(results.outcome("label", cases), "a class passes only if all its cases pass")
        self.assertIsNone(results.outcome("missing", cases))

    def test_collect_ignores_broken_reports(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.xml").write_text(JUNIT)
            Path(d, "b.xml").write_text("<testsuites><testcase")
            self.assertEqual(len(results.collect(Path(d), "*.xml")), 4)

    def test_suite_name_counts_when_classname_is_generic(self):
        cases = results.parse('<testsuites><testsuite name="countLabel">'
                              '<testcase name="one item" classname="test"/></testsuite></testsuites>')
        self.assertTrue(results.outcome("countLabel.one item", cases))
        self.assertTrue(results.outcome("test.one item", cases))


class Scoring(unittest.TestCase):
    def test_a_test_that_did_not_run_does_not_count_as_passing(self):
        v = scoring.platform_verdict("ok", {"a": True, "b": None}, {"c": True})
        self.assertFalse(v["resolved"])
        v = scoring.platform_verdict("ok", {"a": True}, {"c": None})
        self.assertEqual(v["pass_to_pass_broken"], ["c"])
        self.assertFalse(v["resolved"])

    def test_build_failure_is_never_resolved(self):
        self.assertFalse(scoring.platform_verdict("build_failed", {"a": True}, {})["resolved"])

    def test_every_platform_must_pass(self):
        ok, bad = {"resolved": True}, {"resolved": False}
        self.assertTrue(scoring.attempt_resolved({"android": ok, "ios": ok}))
        self.assertFalse(scoring.attempt_resolved({"android": ok, "ios": bad}))
        self.assertFalse(scoring.attempt_resolved({}))

    def test_totals(self):
        a = [{"task": "x", "framework": "flutter", "resolved": True, "patch_bytes": 10,
              "platforms": {"android": {"resolved": True, "status": "ok"}, "ios": {"resolved": True, "status": "ok"}}},
             {"task": "x", "framework": "flutter", "resolved": False, "patch_bytes": 0,
              "platforms": {"android": {"resolved": True, "status": "ok"}, "ios": {"resolved": False, "status": "build_failed"}}}]
        t = runcard.totals(a)
        self.assertEqual((t["resolve_rate"], t["solved_at_least_once"], t["build_failures"], t["empty_patches"]),
                         (0.5, 1, 1, 1))
        self.assertEqual(t["by_platform"], {"android": 1.0, "ios": 0.5})


class Prompt(unittest.TestCase):
    def test_prompt_never_leaks_answers(self):
        t = task()
        text = prompt.build(t)
        self.assertIn(t["input"]["problem_statement"], text)
        for secret in [*t["expected"]["fail_to_pass"], *t["expected"]["test_files"], t["source"]["gold_commit"]]:
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
