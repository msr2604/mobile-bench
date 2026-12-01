"""Checkouts, patches and mining against small local git repositories."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from impl_bench.mine import candidates
from impl_bench.report import render
from impl_bench.workspace import git

ENV = {**os.environ, **git.IDENTITY}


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
