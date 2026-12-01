"""Full runs on the demo tasks with stand-in agents: no model is called."""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from impl_bench.agents.cli import Agent
from impl_bench.core import paths, tasks
from impl_bench.runner import run as runner

needs_node = unittest.skipUnless(shutil.which("node"), "needs Node.js")


@needs_node
class EndToEnd(unittest.TestCase):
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
        card, _ = self.go("printf 'require(\"node:test\").test(\"x\", () => {});\\n' > test/countLabel.test.js")
        self.assertFalse(card["results"][0]["resolved"])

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
        patch = (path.parent / "demo-item-count-plural" / "1" / "patch.diff").read_text()
        self.assertNotIn(str(paths.cache_dir()), patch)

    def test_breaking_the_build_is_reported(self):
        t = json.loads(json.dumps(self.task))
        t["env"]["commands"]["host"]["build"] = "node -e 'require(\"./src/countLabel\")'"
        self.task = t
        card, _ = self.go("echo 'syntax error(' > src/countLabel.js")
        self.assertEqual(card["results"][0]["platforms"]["host"]["status"], "build_failed")
        self.assertEqual(card["totals"]["build_failures"], 1)


if __name__ == "__main__":
    unittest.main()
