import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from impl_bench import cli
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

    def test_test_lists_must_be_lists_of_names(self):
        for expected, problem in (({"fail_to_pass": "countLabel.one item"}, "fail_to_pass must be a list"),
                                  ({"fail_to_pass": []}, "fail_to_pass must be a list"),
                                  ({"fail_to_pass": [1]}, "fail_to_pass must be a list"),
                                  ({"pass_to_pass": {"a": 1}}, "pass_to_pass must be a list"),
                                  ({"test_files": "test/a.js"}, "test_files must be a list")):
            t = task()
            t["expected"] = {**t["expected"], **expected}
            self.assertIn(problem, " ".join(tasks.validate(t)), expected)

    def test_ids_and_paths_cannot_leave_their_folder(self):
        for bad in ("../x", "a/b", "a..b", "Demo", "demo\n", 7):
            self.assertIn("id must be", " ".join(tasks.validate(task(id=bad))), bad)
        for bad in ("/etc/passwd", "../outside.js", "test/../../x.js", "test/", "./test/a.js", "", 3):
            t = task()
            t["expected"] = {**t["expected"], "test_files": [bad]}
            self.assertIn("test_files entry", " ".join(tasks.validate(t)), bad)
        for bad in ("/abs", "../up", "app/../.."):
            t = task()
            t["source"] = {**t["source"], "app_dir": bad}
            t["env"]["commands"]["host"]["report"] = bad
            problems = " ".join(tasks.validate(t))
            self.assertIn("source.app_dir must be a relative path", problems, bad)
            self.assertIn("env.commands.host.report must be a relative path", problems, bad)
        t = task()
        t["source"] = {**t["source"], "app_dir": "apps/My App"}
        t["env"]["commands"]["host"]["report"] = "build/test-results/**/*.xml"
        self.assertEqual(tasks.validate(t), [])

    def test_broken_task_files_give_problem_lines_not_tracebacks(self):
        good = json.loads((Path(tasks.paths.TASKS_DIR) / "demo.jsonl").read_text().splitlines()[0])
        lines = ["{not json", "[1, 2]", json.dumps({**good, "labels": ["host"]}), json.dumps({**good, "source": "x"}),
                 json.dumps({**good, "id": ["a"]}), json.dumps({**good, "id": ["a"], "env": {"commands": ["host"]}}),
                 json.dumps({**good, "labels": {"verified_on": "host"}})]
        with tempfile.TemporaryDirectory() as d:
            Path(d, "demo.jsonl").write_text("\n".join(lines) + "\n")
            loaded, problems = tasks.validate_all(Path(d))
            self.assertEqual(len(loaded), 5)
            text = "\n".join(problems)
            for expected in ("demo.jsonl:1 is not a JSON object", "demo.jsonl:2 is not a JSON object",
                             "demo.jsonl:3 [demo-due-label-today] 'labels' must be an object",
                             "demo.jsonl:4 [demo-due-label-today] 'source' must be an object", "demo.jsonl:5 [['a']] id must be",
                             "duplicate id", "env.commands must be an object", "verified_on must be a list"):
                self.assertIn(expected, text)
            with self.assertRaisesRegex(ValueError, "demo.jsonl:1 is not a JSON object"):
                tasks.load_tasks(tasks_dir=Path(d))

    def test_run_and_verify_refuse_tasks_with_problems(self):
        bad = task()
        bad["expected"] = {**bad["expected"], "test_files": ["../outside.js"]}
        del bad["_file"]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tasks.paths, "TASKS_DIR", Path(d)):
            Path(d, "demo.jsonl").write_text(json.dumps(bad) + "\n")
            for argv in (["run", "--split", "demo", "--agent", "command", "--command", "true"],
                         ["demo", "--agent", "command", "--command", "true"], ["verify", bad["id"]]):
                with self.assertRaisesRegex(SystemExit, "(?s)test_files entry '../outside.js'.*nothing was run"):
                    cli.main(argv)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(["validate"]), 1)
            self.assertIn("test_files entry", out.getvalue())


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

    def test_nothing_is_resolved_without_fail_to_pass_tests(self):
        self.assertFalse(scoring.platform_verdict("ok", {}, {})["resolved"])
        self.assertFalse(scoring.platform_verdict("ok", {}, {"c": True})["resolved"])
        self.assertTrue(scoring.platform_verdict("ok", {"a": True}, {"c": True})["resolved"])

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

    def test_errors_are_counted_but_not_scored(self):
        ok = {"task": "x", "framework": "flutter", "resolved": True, "patch_bytes": 10,
              "platforms": {"android": {"resolved": True, "status": "ok"}}}
        broken = {"task": "y", "framework": "flutter", "resolved": False, "patch_bytes": 0, "error": "the agent exited",
                  "platforms": {"android": {"resolved": False, "status": "error"}}}
        t = runcard.totals([ok, broken])
        self.assertEqual((t["attempts"], t["errors"], t["resolve_rate"]), (2, 1, 1.0))
        self.assertEqual((t["by_framework"], t["by_platform"]), ({"flutter": 1.0}, {"android": 1.0}))
        self.assertIsNone(runcard.totals([broken])["resolve_rate"])


class Prompt(unittest.TestCase):
    def test_prompt_never_leaks_answers(self):
        t = task()
        text = prompt.build(t)
        self.assertIn(t["input"]["problem_statement"], text)
        for secret in [*t["expected"]["fail_to_pass"], *t["expected"]["test_files"], t["source"]["gold_commit"]]:
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
