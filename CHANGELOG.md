# Changelog

Notable changes to Mobile Review Bench. The bench version (in `review_bench/core/__init__.py`) changes whenever scores stop being comparable with earlier versions, for example after a scoring or split change.

## 0.5.0

- **Feedback loop.** Lessons refresh after every run; `review-bench trial` keeps a reviewer lesson only if it helps on the dev split; `review-bench share` and a weekly intake merge results, lessons and judgments from all users; the leaderboard is built from shared full test-split runs.
- **Onboarding.** `doctor`, `init`, `quickstart` and `report`, with settings in `review-bench.toml`.
- **Clean tasks and context tasks.** Clean pull requests measure false alarms; context tasks run with `--context repo`, where the reviewer reads the repository at the pull request commit.
- **Tasks.** 58 tasks across six frameworks, from eleven open-source apps; the dev split gains real tasks so lesson trials have signal (split change: scores are not comparable with 0.4).
- **Licences.** Apache-2.0 for code, CC BY 4.0 for data, third-party notices per source project, and `--exclude-licenses`.

## 0.4.0

- A defect counts as found at the right file and line whatever bucket the reviewer gives; bucket agreement is reported separately.
- Diffs are shown to the reviewer with new-file line numbers.
- Every task runs three times by default; run cards report stability across repeats.
- `alt_lines` and `alt_locations` for bugs that span several lines or files; `also_valid` for real problems that are not the point of a task.
- `review-bench ai-check`, `build-task`, `mine-clean` and `adjudicate`.

## 0.3.0

- Claude Code CLI model provider (`claudecode/<model>`), isolated so the reviewer sees only the pull request.

## 0.2.0

- Modules with enforced boundaries, framework packs, the learning loop and the next-version planner.

## 0.1.0

- First scaffold: task schema, scorer, miner and seeded sample tasks.
