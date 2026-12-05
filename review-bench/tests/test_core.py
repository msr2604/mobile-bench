import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from review_bench.core import diffs, lessonfile, prompt, runcard, scoring
from review_bench.core.packs import load_packs, select_packs
from review_bench.core.tasks import git_ref, load_tasks, validate_all, validate_task

EXPECTED = [{"category": "accessibility", "tags": ["missing_label"], "file": "app/src/Row.kt", "line": 20, "severity": "high"}]


class Packs(unittest.TestCase):
    def test_six_frameworks_all_tasks_valid(self):
        tasks, problems = validate_all()
        self.assertEqual(problems, [])
        self.assertEqual({t["_pack"] for t in tasks}, {"compose", "android_views", "swiftui", "uikit", "flutter", "react_native"})

    def test_selection_filters(self):
        self.assertEqual({p.id for p in select_packs(platform="ios")}, {"swiftui", "uikit", "flutter", "react_native"})
        with self.assertRaises(ValueError):
            select_packs(["kmp"])
        self.assertEqual({t["framework"] for t in load_tasks(packs=["uikit"])}, {"uikit"})
        for t in load_tasks(buckets=["localization"]):
            self.assertIn("localization", [d["category"] for d in t["expected"]["defects"]])
        self.assertNotIn("AGPL-3.0", {t["source"]["license"] for t in load_tasks(exclude_licenses=["AGPL-3.0"])})
        self.assertFalse([t for t in load_tasks(context="diff") if t.get("needs_context")])


class Licences(unittest.TestCase):
    def test_notices_are_up_to_date(self):
        from review_bench.core.notices import render
        from review_bench.core.paths import ROOT

        self.assertEqual((ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"), render(),
                         "run `review-bench notices` after adding or changing tasks")

    def test_every_mined_task_names_a_known_licence(self):
        from review_bench.core.notices import LICENSE_URLS

        for t in load_tasks():
            lic = t["source"]["license"]
            self.assertTrue(lic == "synthetic" or lic in LICENSE_URLS, f"{t['id']}: unknown licence {lic}")



class Scoring(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(scoring.parse_findings("```json\n[]\n```"), ([], True))
        self.assertEqual(scoring.parse_findings("no idea"), ([], False))

    def test_hit_and_noise(self):
        findings = [{"category": "accessibility", "file": "Row.kt", "line": 21}, {"category": "correctness", "file": "x.kt", "line": 1}]
        s = scoring.score(EXPECTED, findings)
        self.assertEqual((s["recall"], s["false_positives"], s["high_found"]), (1.0, 1, 1))

    def test_near_misses(self):
        s = scoring.score(EXPECTED, [{"category": "accessibility", "file": "Row.kt", "line": 25}])
        self.assertEqual(s["near_misses"][0]["kind"], "line_off")

    def test_alt_lines_and_alt_locations_count_as_hits(self):
        key = [{**EXPECTED[0], "line": 56, "alt_lines": [49], "alt_locations": [{"file": "app/src/Sink.kt", "line": 80}]}]
        for finding in ({"file": "Row.kt", "line": 49}, {"file": "Sink.kt", "line": 81}):
            self.assertEqual(scoring.score(key, [{"category": "correctness", **finding}])["recall"], 1.0)
        self.assertEqual(scoring.score(key, [{"category": "correctness", "file": "Sink.kt", "line": 49}])["recall"], 0.0)

    def test_hit_ignores_bucket_but_reports_agreement(self):
        s = scoring.score(EXPECTED, [{"category": "localization", "file": "Row.kt", "line": 20}])
        self.assertEqual((s["recall"], s["bucket_agreed"]), (1.0, []))
        self.assertEqual(s["bucket_mismatches"][0]["given_bucket"], "localization")
        s = scoring.score(EXPECTED, [{"category": "localization", "file": "Row.kt", "line": 20},
                                     {"category": "accessibility", "file": "Row.kt", "line": 21}])
        self.assertEqual((s["bucket_agreed"], s["bucket_mismatches"], s["false_positives"]), ([0], [], 0))


    def test_spraying_does_not_pay(self):
        """Only the first five findings are credited, one defect each; everything else unmatched is noise."""
        spray = [{"category": "correctness", "file": "Row.kt", "line": n} for n in range(100, 140, 5)] + [
            {"category": "accessibility", "file": "Row.kt", "line": 20}]
        s = scoring.score(EXPECTED, spray)
        self.assertEqual((s["recall"], s["false_positives"]), (0.0, 8))
        two = [{**EXPECTED[0], "line": 20}, {**EXPECTED[0], "line": 22}]
        s = scoring.score(two, [{"category": "accessibility", "file": "Row.kt", "line": 21}])
        self.assertEqual(s["recall"], 0.5)  # one finding between two defects earns one, not both

    def test_also_valid_is_not_noise(self):
        also = [{"file": "app/src/Row.kt", "line": 30, "note": "no error state"}]
        findings = [{"category": "correctness", "file": "Row.kt", "line": 31}, {"category": "correctness", "file": "Row.kt", "line": 60}]
        s = scoring.score(EXPECTED, findings, also_valid=also)  # line 20 is the key; 31 is also valid; 60 is noise
        self.assertEqual((s["recall"], s["also_valid_found"], s["false_positives"]), (0.0, 1, 1))


class Prompt(unittest.TestCase):
    def test_prompt_has_buckets_and_lessons(self):
        text = prompt.system_prompt(["Check lifecycle."])
        self.assertIn("lifecycle_concurrency", text)
        self.assertIn("Check lifecycle.", text)
        task = load_tasks(packs=["flutter"])[0]
        self.assertIn("Flutter", prompt.task_prompt(task, load_packs()["flutter"]))


    def test_diff_gets_new_file_line_numbers(self):
        diff = "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -5,2 +7,3 @@\n ctx\n-old\n+new\n+more"
        lines = prompt.number_diff(diff).splitlines()
        self.assertEqual([ln.split()[0] for ln in lines[4:] if ln.split()[0].isdigit()], ["7", "8", "9"])
        self.assertTrue(lines[5].strip().startswith("-old"))


class Diffs(unittest.TestCase):
    def test_paths_with_spaces(self):
        from review_bench.core.diffs import changed_files, new_file_lines

        diff = "diff --git a/WMF Framework/A.swift b/WMF Framework/A.swift\n--- a/WMF Framework/A.swift\t\n+++ b/WMF Framework/A.swift\t\n@@ -1,1 +1,2 @@\n ctx\n+new"
        self.assertEqual(changed_files(diff), ["WMF Framework/A.swift"])
        self.assertEqual(new_file_lines(diff)[("WMF Framework/A.swift", 2)], "+new")


class AICheck(unittest.TestCase):
    def test_verdict_and_parse(self):
        from review_bench.label import aicheck

        good = '{"defects": [{"index": 0, "matches_fix": true, "real_bug": true, "visible_in_diff": true, "bucket_ok": false}], "also_valid_problems": []}'
        data = aicheck.parse("Here you go:\n" + good, 1)
        self.assertEqual(aicheck.verdict(data), "agree")  # another reasonable bucket is fine
        data["defects"][0]["visible_in_diff"] = False
        self.assertEqual(aicheck.verdict(data), "disagree")
        self.assertIsNone(aicheck.parse(good, 2))  # wrong number of defects

    def test_clean_verdict(self):
        from review_bench.label import aicheck

        self.assertEqual(aicheck.clean_verdict({"defects_found": [{"severity": "low"}]}), "agree")
        self.assertEqual(aicheck.clean_verdict({"defects_found": [{"severity": "high"}]}), "disagree")
        self.assertIsNone(aicheck.parse_clean("no json"))

    def test_seeded_task_prompt_uses_the_seeding_note(self):
        from review_bench.label import aicheck

        task = load_tasks(packs=["compose"], split="dev")[0]
        text = aicheck.prompt_for(task, "Jetpack Compose")
        self.assertIn("Seeded task", text)
        self.assertIn(f"line {task['expected']['defects'][0]['line']}", text)



class Recheck(unittest.TestCase):
    def test_compare_place_bucket_and_alt_lines(self):
        from review_bench.label import recheck

        key = [{"file": "app/src/A.kt", "line": 40, "category": "correctness", "alt_lines": [50]}]
        same = [{"file": "A.kt", "line": 42, "bucket": "correctness"}]
        self.assertEqual(recheck.compare(key, same)[0], {"index": 0, "place": True, "match": True, "relabel_buckets": ["correctness"]})
        other_bucket = recheck.compare(key, [{"file": "app/src/A.kt", "line": 51, "bucket": "compatibility"}])[0]
        self.assertTrue(other_bucket["place"])  # near an alt line
        self.assertFalse(other_bucket["match"])
        far = recheck.compare(key, [{"file": "app/src/A.kt", "line": 45, "bucket": "correctness"}, {"file": "B.kt", "line": 40}])[0]
        self.assertFalse(far["place"])
        self.assertFalse(recheck.compare(key, [{"file": "A.kt", "line": "x"}])[0]["place"])

    def test_blind_prompt_hides_the_key(self):
        from review_bench.label import recheck

        task = next(t for t in load_tasks(split="test") if t["origin"] == "mined" and not t["expected"].get("clean"))
        task = {**task, "labels": {**task["labels"], "evidence": "SECRET-EVIDENCE"}}
        with unittest.mock.patch("review_bench.label.recheck.fix_diff", return_value="FIX-DIFF"):
            text = recheck.prompt_for(task, "Test")
        self.assertIn("FIX-DIFF", text)
        self.assertNotIn("SECRET-EVIDENCE", text)
        self.assertNotIn(task["expected"]["defects"][0]["category"] + ",", text)

    def test_explained_recheck_mismatch_can_be_accepted(self):
        from review_bench.core.tasks import _label_problems

        base = {"labelled_by": "x", "status": "accepted", "evidence": "e",
                "ai_check": {"model": "m", "verdict": "agree", "date": "2026-12-02"}}
        self.assertEqual(_label_problems({**base, "recheck": {"date": "2026-12-02", "match": True}}), [])
        miss = {**base, "recheck": {"date": "2026-12-02", "match": False}}
        self.assertTrue(_label_problems(miss))
        self.assertEqual(_label_problems({**miss, "notes": "bucket kept: ..."}), [])


class FullDiff(unittest.TestCase):
    def test_full_context_swaps_in_the_whole_pr_and_keeps_the_task_set(self):
        diff_ids = [t["id"] for t in load_tasks(split="test", context="diff")]
        full = load_tasks(split="test", context="full")
        self.assertEqual([t["id"] for t in full], diff_ids)
        with_full = {t["id"]: t["input"]["full_diff"] for t in load_tasks(split="test") if t["input"].get("full_diff")}
        self.assertTrue(with_full)
        for t in full:
            self.assertNotIn("full_diff", t["input"])
            if t["id"] in with_full:
                self.assertEqual(t["input"]["diff"], with_full[t["id"]])

    def test_full_diff_must_keep_every_trimmed_line(self):
        from review_bench.core.packs import load_packs
        from review_bench.core.tasks import validate_task

        task = next(t for t in load_tasks(split="test") if t["input"].get("full_diff") and not t["expected"].get("clean"))
        pack = load_packs()[task["_pack"]]
        self.assertEqual(validate_task(task, pack), [])
        from review_bench.core.diffs import new_file_lines

        d = task["expected"]["defects"][0]
        code = new_file_lines(task["input"]["diff"])[(d["file"], d["line"])]
        broken = {**task, "input": {**task["input"], "full_diff": task["input"]["full_diff"].replace("\n" + code + "\n", "\n" + code + " changed\n")}}
        self.assertTrue(any("full_diff" in p for p in validate_task(broken, pack)))

    def test_full_check_skips_labelled_lines_and_minor_claims(self):
        from review_bench.label.fullcheck import claims_to_check

        task = {"input": {"diff": "diff --git a/A.kt b/A.kt\n--- a/A.kt\n+++ b/A.kt\n@@ -1,1 +1,2 @@\n x\n+y"}}
        found = [{"file": "A.kt", "line": 2, "severity": "high"}, {"file": "A.kt", "line": 9, "severity": "medium"},
                 {"file": "B.kt", "line": 3, "severity": "low"}, {"file": "B.kt", "line": "x", "severity": "high"}]
        self.assertEqual(claims_to_check(task, found), [found[1]])

    def test_noise_files_are_recognised(self):
        from review_bench.mine.full import NOISE

        for path in ("app/src/main/res/values-de/strings.xml", "ios/Podfile.lock", "lib/a.g.dart", "App.xcodeproj/project.pbxproj",
                     "Wikipedia/fr.lproj/Localizable.strings", "src/locale/locales/de/messages.po", "img/icon.png"):
            self.assertTrue(NOISE.search(path), path)
        for path in ("app/src/main/res/values/strings.xml", "Wikipedia/en.lproj/Localizable.strings", "lib/main.dart",
                     "src/screens/Settings.tsx"):
            self.assertFalse(NOISE.search(path), path)


class Files(unittest.TestCase):
    def test_run_card_roundtrip(self):
        result = {"task_id": "t1", "pack": "compose", "split": "dev", "origin": "seeded",
                  "expected_buckets": ["accessibility"], "expected_severities": ["high"],
                  **scoring.score(EXPECTED, [])}
        card = runcard.build_card({"model": "mockllm/model"}, [result])
        with tempfile.TemporaryDirectory() as d:
            runcard.write_card(card, Path(d))
            self.assertEqual(runcard.load_cards(Path(d))[0]["totals"]["recall"], 0.0)
        self.assertNotIn("why", json.dumps(card))  # no reviewer text in cards

    def test_clean_task_scoring_and_card(self):
        quiet = scoring.score([], [])
        noisy = scoring.score([], [{"category": "correctness", "file": "Row.kt", "line": 5}])
        excused = scoring.score([], [{"category": "correctness", "file": "Row.kt", "line": 5}],
                                also_valid=[{"file": "app/Row.kt", "line": 5, "note": "minor"}])
        self.assertEqual((quiet["clean_pass"], noisy["clean_pass"], excused["clean_pass"]), (True, False, True))
        rows = [{"task_id": "c1", "repeat": i, "pack": "compose", "split": "test", "origin": "mined",
                 "expected_buckets": [], "expected_severities": [], **r} for i, r in enumerate([quiet, noisy], 1)]
        t = runcard.build_card({"model": "m"}, rows)["totals"]
        self.assertEqual((t["clean_tasks"], t["clean_pass_rate"], t["noise_per_clean_task"]), (1, 0.5, 0.5))

    def test_repeats_show_unstable_tasks(self):
        def attempt(repeat, findings):
            return {"task_id": "t1", "repeat": repeat, "pack": "compose", "split": "test", "origin": "mined",
                    "expected_buckets": ["accessibility"], "expected_severities": ["high"], **scoring.score(EXPECTED, findings)}
        hit = [{"category": "accessibility", "file": "Row.kt", "line": 20}]
        card = runcard.build_card({"model": "m", "repeats": 3}, [attempt(1, hit), attempt(2, []), attempt(3, hit)])
        self.assertEqual((card["totals"]["tasks"], card["totals"]["attempts"]), (1, 3))
        self.assertAlmostEqual(card["totals"]["recall"], 0.6667, places=3)
        self.assertEqual(card["stability"]["recall_by_repeat"], [1.0, 0.0, 1.0])
        self.assertEqual(card["stability"]["unstable_tasks"], ["t1"])

    def test_lesson_roundtrip_and_reviewer_tips(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ok = lessonfile.Lesson(id="a", title="A", scope="reviewer", status="accepted", lesson="Check X.", source_splits=["dev"])
            leak = lessonfile.Lesson(id="b", title="B", scope="reviewer", status="accepted", lesson="Check Y.", source_splits=["test"])
            lessonfile.save(ok, root)
            lessonfile.save(leak, root)
            self.assertEqual(lessonfile.load_all(root, "accepted")[0].lesson, "Check X.")
            self.assertEqual(lessonfile.reviewer_tips(root), ["Check X."])



class Hardening(unittest.TestCase):
    """Fixes from the December 2026 review: scoring loopholes, odd line breaks, values that reach git."""

    def test_same_spot_twice_is_credited_once(self):
        key = [{"file": "A.kt", "line": 10, "category": "correctness", "severity": "high"},
               {"file": "A.kt", "line": 12, "category": "lifecycle", "severity": "high"}]
        twice = [{"file": "A.kt", "line": 11, "category": "correctness"}] * 2
        self.assertEqual(scoring.score(key, twice)["found"], [0])
        both = [{"file": "A.kt", "line": 10, "category": "correctness"}, {"file": "A.kt", "line": 12, "category": "lifecycle"}]
        self.assertEqual(scoring.score(key, both)["found"], [0, 1])

    def test_parse_prefers_the_array_with_findings(self):
        finding = '[{"file": "A.kt", "line": 3, "category": "correctness"}]'
        self.assertEqual(len(scoring.parse_findings(f"The list was [] before. {finding}")[0]), 1)
        self.assertEqual(scoring.parse_findings("No problems: []"), ([], True))
        self.assertEqual(scoring.parse_findings("See [1] and [2, 3]."), ([], False))
        self.assertEqual(scoring.parse_findings('```json\n["looks fine"]\n```'), ([], False))
        self.assertEqual(scoring.score([], [{"file": "A.kt", "line": 1e999}])["false_positives"], 1)  # no crash on an infinite line

    def test_only_newlines_split_a_diff(self):
        diff = ("diff --git a/A.kt b/A.kt\n--- a/A.kt\n+++ b/A.kt\n@@ -1,2 +1,3 @@\n one\n"
                "+two\u2028still two\x0cand still\n three\r\n")
        self.assertEqual(sorted(n for _, n in diffs.new_file_lines(diff)), [1, 2, 3])
        self.assertEqual(diffs.new_file_lines(diff)[("A.kt", 3)], " three")

    def test_values_that_reach_git_are_checked(self):
        task = next(t for t in load_tasks() if t["origin"] == "mined")
        pack = load_packs()[task["_pack"]]
        self.assertEqual(validate_task(task, pack), [])
        for bad in ("--output=/tmp/x", "HEAD", "abc; rm -rf ~"):
            hostile = {**task, "source": {**task["source"], "pr_commit": bad}}
            self.assertTrue(any("pr_commit" in p for p in validate_task(hostile, pack)), bad)
            with self.assertRaises(ValueError):
                git_ref(hostile, "pr_commit")
        hostile = {**task, "source": {**task["source"], "repo": "../../etc"}}
        self.assertTrue(any("owner/name" in p for p in validate_task(hostile, pack)))

    def test_snapshot_drops_agent_instruction_files(self):
        import tempfile
        from pathlib import Path

        from review_bench.runner.context import strip_agent_files

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ("CLAUDE.md", "app/AGENTS.md", ".claude/settings.json", "app/.cursor/rules/a.mdc", "app/Main.kt", "README.md"):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text("x")
            strip_agent_files(root)
            left = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
            self.assertEqual(left, ["README.md", "app/Main.kt"])

if __name__ == "__main__":
    unittest.main()



class Intervals(unittest.TestCase):
    def test_resample_whole_tasks(self):
        from review_bench.core.runcard import intervals

        def r(task, found, expected, clean=None):
            return {"task_id": task, "found": found, "expected_buckets": expected, "clean_pass": clean}

        results = [r("b1", [0], ["correctness"]), r("b1", [0], ["correctness"]), r("b2", [], ["correctness"]),
                   r("b2", [], ["correctness"]), r("c1", [], [], True), r("c1", [], [], True), r("c2", [], [], False),
                   r("c2", [], [], False)]
        out = intervals(results, draws=500)
        for metric in ("recall", "clean_pass_rate", "review_score"):
            lo, hi = out[metric]
            self.assertTrue(0 <= lo <= hi <= 1)
        self.assertEqual(out["recall"], (0.0, 1.0))
        one = [r("b1", [0], ["correctness"])]
        self.assertEqual(intervals(one)["recall"], (1.0, 1.0))
        self.assertNotIn("clean_pass_rate", intervals(one))
