"""Checkouts, patches and mining against small local git repositories."""

import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from impl_bench.mine import candidates
from impl_bench.report import render
from impl_bench.workspace import execute, git

ENV = git.env()  # like the harness: the tests must not depend on the developer's own git configuration


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, env=ENV)


class Checkout(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        sh(self.repo, "git", "init", "-q")
        (self.repo / ".gitattributes").write_text("tests export-ignore\n")
        (self.repo / ".gitignore").write_text("local.properties\n")
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "a_test.txt").write_text("kept\n")
        (self.repo / "local.properties").write_text("sdk=1\n")
        sh(self.repo, "git", "add", "-A", "--force")
        sh(self.repo, "git", "commit", "-qm", "base")

    def test_export_matches_a_real_checkout(self):
        dest = self.tmp / "out"
        git.export(self.repo, "HEAD", dest)
        self.assertTrue((dest / "tests" / "a_test.txt").exists(), "export-ignore must not drop files")
        self.assertFalse((dest / ".git").exists())

    def test_edits_to_tracked_but_ignored_files_reach_the_patch(self):
        dest = self.tmp / "out"
        git.export(self.repo, "HEAD", dest)
        base = git.snapshot(dest)
        (dest / "local.properties").write_text("sdk=2\n")
        self.assertIn(b"local.properties", git.patch_since(dest, base))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edited(self, name="out"):
        """An agent-style checkout with one edit, and its base commit."""
        dest = self.tmp / name
        git.export(self.repo, "HEAD", dest)
        base = git.snapshot(dest)
        (dest / "tests" / "a_test.txt").write_text("changed\n")
        return dest, base

    def test_the_users_git_configuration_does_not_change_the_patch(self):
        config = self.tmp / "gitconfig"
        config.write_text("[diff]\n\tnoprefix = true\n\texternal = false\n[commit]\n\tgpgsign = true\n"
                          "[core]\n\thooksPath = /nonexistent\n")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(config)}):
            dest, base = self.edited()
            patch = git.patch_since(dest, base)
            check = self.tmp / "check"
            git.export(self.repo, "HEAD", check)
            self.assertIsNone(git.apply_patch(check, patch))
        self.assertIn(b"--- a/tests/a_test.txt", patch)
        self.assertEqual((check / "tests" / "a_test.txt").read_text(), "changed\n")

    def test_git_settings_written_by_the_agent_are_not_used(self):
        dest, base = self.edited()
        mark, hook = self.tmp / "ran", self.tmp / "hook.sh"
        hook.write_text(f"#!/bin/sh\ntouch '{mark}'\n")
        hook.chmod(0o755)
        for git_dir in (dest / ".git", git._own_git_dir(dest)):  # its own .git, and the harness's copy beside it
            for key, value in (("core.fsmonitor", str(hook)), ("diff.noprefix", "true"), ("diff.external", str(hook))):
                sh(dest, "git", f"--git-dir={git_dir}", "config", key, value)
        patch = git.patch_since(dest, base)
        self.assertFalse(mark.exists(), "the harness ran a program named in the agent's .git/config")
        self.assertIn(b"+++ b/tests/a_test.txt", patch)

    def test_a_patch_applies_when_the_temporary_folder_is_inside_a_repository(self):
        dest, base = self.edited()
        patch = git.patch_since(dest, base)
        outer = self.tmp / "outer"
        outer.mkdir()
        sh(outer, "git", "init", "-q")
        check = outer / "tmp" / "check"
        git.export(self.repo, "HEAD", check)
        self.assertIsNone(git.apply_patch(check, patch))
        self.assertEqual((check / "tests" / "a_test.txt").read_text(), "changed\n")
        self.assertIsNotNone(git.apply_patch(check, patch), "a patch that does not fit is an error, not a skip")

    def test_paths_with_spaces_and_other_alphabets_stay_whole(self):
        names = ["My App Tests/FooTests.swift", "Zusätze/größe.swift"]
        for name in names:
            (self.repo / name).parent.mkdir(exist_ok=True)
            (self.repo / name).write_text("x\n")
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-qm", "Add tests")
        self.assertEqual(sorted(git.changed_files(self.repo, "HEAD~1", "HEAD")), sorted(names))
        found = candidates.find(self.repo, "swiftui", "2000-01-01")
        self.assertEqual((found[0]["tests"], found[0]["code"]), (names[:1], names[1:]))


class HiddenTests(unittest.TestCase):
    """copy_files_from: the hidden test files from the fix replace whatever the checkout has."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo, self.dest = self.tmp / "repo", self.tmp / "check"
        (self.repo / "tests").mkdir(parents=True)
        self.dest.mkdir()
        sh(self.repo, "git", "init", "-q")
        (self.repo / "tests" / "run.sh").write_text("#!/bin/sh\n")
        (self.repo / "tests" / "run.sh").chmod(0o755)
        (self.repo / "tests" / "a_test.txt").write_text("hidden\n")
        sh(self.repo, "git", "add", "-A")
        sh(self.repo, "git", "commit", "-qm", "fix")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_files_keep_their_executable_bit(self):
        git.copy_files_from(self.repo, "HEAD", ["tests/run.sh", "tests/a_test.txt"], self.dest)
        self.assertTrue(os.access(self.dest / "tests" / "run.sh", os.X_OK))
        self.assertFalse(os.access(self.dest / "tests" / "a_test.txt", os.X_OK))

    def test_a_file_the_fix_does_not_have_is_removed(self):
        (self.dest / "old_test.txt").write_text("stale\n")
        git.copy_files_from(self.repo, "HEAD", ["old_test.txt"], self.dest)
        self.assertFalse((self.dest / "old_test.txt").exists())

    def test_a_git_failure_is_an_error_and_removes_nothing(self):
        (self.dest / "tests").mkdir()
        (self.dest / "tests" / "a_test.txt").write_text("agent's own\n")
        with self.assertRaises(RuntimeError):
            git.copy_files_from(self.repo, "0" * 40, ["tests/a_test.txt"], self.dest)
        self.assertTrue((self.dest / "tests" / "a_test.txt").exists())

    def test_a_folder_is_an_error(self):
        for entry in ("tests", "tests/"):
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                git.copy_files_from(self.repo, "HEAD", [entry], self.dest)

    def test_a_link_left_in_place_of_a_test_file_is_replaced(self):
        (self.dest / "tests").mkdir()
        (self.dest / "app.txt").write_text("app\n")
        (self.dest / "tests" / "a_test.txt").symlink_to("../app.txt")
        git.copy_files_from(self.repo, "HEAD", ["tests/a_test.txt"], self.dest)
        self.assertFalse((self.dest / "tests" / "a_test.txt").is_symlink())
        self.assertEqual((self.dest / "tests" / "a_test.txt").read_text(), "hidden\n")
        self.assertEqual((self.dest / "app.txt").read_text(), "app\n")


class Commands(unittest.TestCase):
    def test_a_timed_out_step_takes_its_child_processes_with_it(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        task = {"source": {}, "env": {"commands": {"host": {"test": "sleep 60 & echo $! > child.pid; wait"}}}}
        status, _, seconds = execute.run_platform(tmp, task, "host", ["t"], tmp / "test.log", timeout=1)
        self.assertEqual(status, "test_timeout")
        self.assertLess(seconds, 30)
        self.assertFalse(alive(int((tmp / "child.pid").read_text())), "the step's child process is still running")


def alive(pid: int, wait: float = 5.0) -> bool:
    """Whether the process is still there after giving it a moment to go."""
    end = time.monotonic() + wait
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        time.sleep(0.05)
    return True


class Mining(unittest.TestCase):
    def test_pull_requests_merged_with_merge_commits_are_found(self):
        repo = Path(tempfile.mkdtemp())
        sh(repo, "git", "init", "-q", "-b", "main")
        (repo / "App.kt").write_text("v1\n")
        sh(repo, "git", "add", "-A")
        sh(repo, "git", "commit", "-qm", "start")
        sh(repo, "git", "checkout", "-qb", "fix")
        (repo / "App.kt").write_text("v2\n")
        (repo / "src" / "test").mkdir(parents=True)
        (repo / "src" / "test" / "AppTest.kt").write_text("test\n")
        sh(repo, "git", "add", "-A")
        sh(repo, "git", "commit", "-qm", "Fix the crash")
        sh(repo, "git", "checkout", "-q", "main")
        sh(repo, "git", "merge", "-q", "--no-ff", "fix", "-m", "Merge pull request #7 from someone/fix\n\nFix the crash")
        found = candidates.find(repo, "compose", "2000-01-01")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["message"], "Fix the crash")
        d = candidates.draft(found[0], "compose", "owner/app", "MIT")
        self.assertTrue(d["id"].endswith(found[0]["sha"][:7]), "ids carry the commit so they stay unique")


class Report(unittest.TestCase):
    def card(self, created, rate, **selection):
        return {"created": created, "agent": {"kind": "claude-code", "model": "sonnet", "shell": True},
                "selection": {"split": "test", **selection}, "partial": False,
                "totals": {"resolve_rate": rate, "by_framework": {}, "tasks": 1, "attempts": 1}}

    def test_filtered_runs_do_not_replace_full_runs(self):
        full, debug = self.card("1", 0.2), self.card("2", 1.0, ids=["x"])
        self.assertEqual(render.latest_per_agent([full, debug]), [full])
        self.assertIn("ids x", render.table([debug]))


if __name__ == "__main__":
    unittest.main()
