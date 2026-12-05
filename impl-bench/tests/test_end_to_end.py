"""Full runs on the demo tasks with stand-in agents: no model is called."""

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from impl_bench import cli
from impl_bench.agents import cli as agents
from impl_bench.agents.cli import Agent
from impl_bench.core import paths, scoring, tasks
from impl_bench.runner import run as runner
from impl_bench.verify import check
from impl_bench.workspace import execute, git
from tests.test_workspace import alive

needs_node = unittest.skipUnless(shutil.which("node"), "needs Node.js")
# What an agent that edits tests would write: the hidden tests' names, with bodies that always pass.
FAKE_TESTS = ("const { describe, test } = require('node:test');\n"
              "describe('countLabel', () => {\n"
              "  for (const name of ['several items', 'empty list', 'one item']) test(name, () => {});\n"
              "});\n")


class Sandbox(unittest.TestCase):
    """Runs and the cache go to a temporary folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.env = {k: os.environ.get(k) for k in ("IMPL_BENCH_RUNS", "IMPL_BENCH_CACHE")}
        os.environ["IMPL_BENCH_RUNS"] = str(Path(self.tmp, "runs"))
        os.environ["IMPL_BENCH_CACHE"] = str(Path(self.tmp, "cache"))
        self.task = tasks.load_tasks(split="demo", ids=["demo-item-count-plural"])[0]

    def tearDown(self):
        for k, v in self.env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def go(self, command):
        card, path = runner.run([self.task], Agent(kind="command", command=command), progress=lambda *_: None)
        return card, path


@needs_node
class EndToEnd(Sandbox):
    def test_the_real_fix_resolves(self):
        gold = paths.DEMO_DIR / "item-count" / "gold" / "src"
        card, path = self.go(f"cp {gold}/countLabel.js src/")
        a = card["results"][0]
        self.assertTrue(a["resolved"], a)
        self.assertEqual(a["platforms"]["host"]["fail_to_pass_passed"], 2)
        self.assertEqual(json.loads(path.read_text())["totals"]["resolve_rate"], 1.0)
        self.assertTrue((path.parent / "demo-item-count-plural" / "1" / "patch.diff").read_bytes())

    def test_doing_nothing_fails(self):
        card, _ = self.go("true")
        a = card["results"][0]
        self.assertFalse(a["resolved"])
        self.assertEqual(a["patch_bytes"], 0)

    def test_editing_tests_does_not_help(self):
        command = f"cat > test/countLabel.test.js <<'JS'\n{FAKE_TESTS}JS\n"
        hidden = (paths.DEMO_DIR / "item-count" / "gold" / "test" / "countLabel.test.js").read_text()
        copy, seen = git.copy_files_from, []

        def watched(repo, commit, files, dest):
            seen.append((dest / files[0]).read_text())
            copy(repo, commit, files, dest)
            seen.append((dest / files[0]).read_text())

        with mock.patch.object(git, "copy_files_from", watched):
            card, _ = self.go(command)
        self.assertEqual(seen, [FAKE_TESTS, hidden], "the agent's test file must be replaced by the hidden one")
        a = card["results"][0]
        self.assertFalse(a["resolved"])
        self.assertEqual(a["platforms"]["host"]["fail_to_pass_passed"], 0)
        # The same edit does fool a check that leaves the agent's test file in place, so the above means something.
        with mock.patch.object(git, "copy_files_from", lambda *_: None):
            card, _ = self.go(command)
        self.assertTrue(card["results"][0]["resolved"])

    def test_agent_cannot_see_the_fix_in_git_history(self):
        card, path = self.go("git log --all --oneline > seen.txt; git tag > tags.txt")
        patch = (path.parent / "demo-item-count-plural" / "1" / "patch.diff").read_text()
        self.assertIn("+", patch)
        self.assertNotIn("gold", patch)
        self.assertEqual(patch.count("+++ b/seen.txt"), 1)
        self.assertIn("base", patch, "the agent's repository has one commit, named base")

    def test_one_broken_attempt_does_not_lose_the_run(self):
        t = json.loads(json.dumps(self.task))
        t["expected"]["test_files"] = ["../outside.js"]
        card, path = runner.run([t, self.task], Agent(kind="command", command="true"), progress=lambda *_: None)
        broken, fine = card["results"]
        self.assertIn("outside the checkout", broken["error"])
        self.assertEqual(broken["platforms"]["host"]["status"], "error")
        self.assertNotIn("error", fine)
        self.assertEqual(card["totals"]["errors"], 1)
        self.assertTrue(path.exists())

    def test_agent_works_outside_the_cache(self):
        card, path = self.go("pwd > where.txt")
        self.assertNotIn("error", card["results"][0], card["results"][0].get("error"))
        patch = (path.parent / "demo-item-count-plural" / "1" / "patch.diff").read_text()
        self.assertNotIn(str(paths.cache_dir()), patch)

    def test_the_agent_cannot_read_the_task_id_from_its_paths(self):
        card, path = self.go("pwd > where.txt; echo {prompt_file} >> where.txt; cat {prompt_file} > prompt-seen.txt; "
                             "env | grep -c demo-item-count > env-hits.txt; true")
        self.assertNotIn("error", card["results"][0])
        out = path.parent / "demo-item-count-plural" / "1"
        patch = (out / "patch.diff").read_text()
        self.assertIn("prompt.md", patch)
        self.assertIn("env-hits.txt\n@@ -0,0 +1 @@\n+0\n", patch, "the task id is in the agent's environment")
        self.assertIn("+" + self.task["input"]["problem_statement"], patch, "the prompt file must be readable")
        self.assertNotIn("demo-item-count", patch, "a task id can carry words from the fix")
        self.assertEqual((out / "prompt.md").read_text().splitlines()[4], self.task["input"]["problem_statement"])
        self.assertTrue((out / "agent.log").exists())

    def test_nothing_the_agent_started_is_left_running(self):
        card, path = self.go("nohup sleep 60 > /dev/null 2>&1 & echo $! > child.pid")
        patch = (path.parent / "demo-item-count-plural" / "1" / "patch.diff").read_text()
        pid = int(patch.split("@@\n+")[1].split()[0])
        self.assertFalse(alive(pid), "a process the agent left behind was still running during scoring")

    def test_a_crashed_agent_is_an_error_not_a_failed_attempt(self):
        card, path = self.go("echo 'Invalid API key'; exit 3")
        a = card["results"][0]
        self.assertIn("exited with code 3", a["error"])
        self.assertEqual((a["resolved"], a["platforms"]["host"]["status"], a["agent"]["exit_code"]), (False, "error", 3))
        self.assertEqual((card["totals"]["errors"], card["totals"]["resolve_rate"]), (1, None))
        out = path.parent / "demo-item-count-plural" / "1"
        self.assertIn("exited with code 3", (out / "error.txt").read_text())
        self.assertIn("Invalid API key", (out / "agent.log").read_text())
        self.assertFalse((out / "test-host.log").exists(), "a broken run is not scored")

    def test_the_command_line_fails_when_an_attempt_errored(self):
        def demo(command):
            with contextlib.redirect_stdout(io.StringIO()) as text:
                code = cli.main(["demo", "--agent", "command", "--command", command])
            return code, text.getvalue()

        self.assertEqual(demo("true")[0], 0)
        code, text = demo("exit 3")
        self.assertEqual(code, 1)
        self.assertIn("2 attempts ended in an error", text)

    def test_breaking_the_build_is_reported(self):
        t = json.loads(json.dumps(self.task))
        t["env"]["commands"]["host"]["build"] = "node -e 'require(\"./src/countLabel\")'"
        self.task = t
        card, _ = self.go("echo 'syntax error(' > src/countLabel.js")
        self.assertEqual(card["results"][0]["platforms"]["host"]["status"], "build_failed")
        self.assertEqual(card["totals"]["build_failures"], 1)


class AgentFailures(unittest.TestCase):
    def test_what_counts_as_a_broken_run(self):
        self.assertIsNone(agents.failure(agents.AgentResult(0, 1.0)))
        self.assertIsNone(agents.failure(agents.AgentResult(None, 1.0, timed_out=True)), "a timeout is still scored")
        self.assertIn("code 1", agents.failure(agents.AgentResult(1, 1.0)))
        self.assertIn("reported an error", agents.failure(agents.AgentResult(0, 1.0, details={"is_error": True})))


class Verify(Sandbox):
    def verify(self, base_status, base_outcome):
        def run_platform(checkout, task, platform, test_ids, log_path, **_):
            if "base" in log_path.name:
                return base_status, base_outcome, 1.0
            return scoring.OK, dict.fromkeys(test_ids, True), 1.0

        with mock.patch.object(execute, "run_platform", run_platform):
            return check.verify(self.task, "host", log_dir=Path(self.tmp, "logs"))

    def test_a_base_run_that_did_not_finish_proves_nothing(self):
        exp = self.task["expected"]
        failing = {**dict.fromkeys(exp["fail_to_pass"], False), **dict.fromkeys(exp["pass_to_pass"], True)}
        self.assertTrue(self.verify(scoring.OK, failing)["verified"])
        for status in ("test_timeout", "setup_failed"):
            report = self.verify(status, dict.fromkeys(failing))
            self.assertFalse(report["verified"], status)
            self.assertIn(f"base commit: {status}", " ".join(report["problems"]))
        # Hidden tests that do not compile before the feature exists count as failing (the fix commit built fine).
        self.assertTrue(self.verify("build_failed", dict.fromkeys(failing))["verified"])


if __name__ == "__main__":
    unittest.main()
