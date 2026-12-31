# Changelog

Notable changes to Mobile Review Bench. The bench version (in `review_bench/core/__init__.py`) changes whenever scores stop being comparable with earlier versions: after a change to scoring, the reviewer prompt, the splits or the test answer keys. Scores from different versions should not be compared.

## Unreleased

No scores, keys or tasks changed.

- The twelve bench 0.8 run cards are published in [docs/data/bench-0.8](docs/data/bench-0.8), so anyone can rebuild the results tables and see each task's result.
- The leaderboard now includes Gemini 4 Neon's two 0.8 runs, and counts only runs with at least three attempts per task.
- Results show decoys apart from ordinary clean pull requests.
- Limitations name a clue in the wording of bug and clean pull requests.
- Shared lessons: every text field must be one line and no heading. Before, a line hidden in `why` could replace the checked lesson when the file was read back.
- The weekly intake job now fails when the intake crashes.

## 0.8.0 - 2026-12-20

Scores are not comparable with 0.7. Published results are now 0.8's for the four Claude models, Gemini 4 Hydrogen and Gemini 4 Neon (High setting, diff and full diffs, three attempts). Neon scores 67% in both modes: it finds the most bugs (95%) but passes 52% of clean pull requests. The leaderboard now shows bench 0.8.

- 21 new test tasks and one older clean task retired (116 in all; test split 92, of which 81 diff-mode: 40 bugs in 37 pull requests and 44 clean pull requests).
  - 9 subtler bug tasks from Firefox, Bluesky, Immich, ente, Thunderbird and Pocket Casts.
  - 12 **decoy** clean pull requests, two per framework: correct code that looks wrong at a glance, such as a force unwrap guarded a few lines up or a closure that drops `[weak self]` because it no longer uses `self`. `labels.decoy` says what looks wrong and why it is fine. They were chosen by reading, not by running a model under test.
- New `--context full`: the reviewer sees the whole PR commit (`input.full_diff`) instead of the trimmed diff, so the bug sits among every other change. Labels are unchanged, because both use the same new-file line numbers. Lockfiles, generated code, Xcode project files, binaries and translations are left out, and the largest unlabelled files are dropped past 1,500 changed lines or 2,500 lines in all. 48 of the 100 mined tasks have a full diff; the rest already show the whole PR. `review-bench full-diffs` builds them.
- The extra code in full diffs was searched for real problems (Claude Opus) and each finding checked by a second model (Gemini 4 Hydrogen; Claude Sonnet for one 451-file PR that Hydrogen could not answer). The 74 confirmed ones are new `also_valid` entries; `labels.full_check` records the check.
- Labels: new `review-bench recheck` re-labels each mined task blind (no key, no evidence note) with a fresh model session and compares; `--clean` runs a second clean search. It replaces the seven-day human re-check. All mined labels are now `accepted`; disagreements are explained in `labels.notes`. One test key gained an `also_valid` line (the Wikipedia saved-list toggle).
- `source.fix_paths` names where the fix lands when a file moved after the PR, so the label checks can read it.
- Label tools can use `antigravity/` and `claudecode/` models (registered as an Inspect AI provider entry point).

Fixes from a review of 0.8 before its first runs:

- Answer keys. The 21 spots on clean pull requests that at least four of the six reviewers flagged in the 0.7 runs were each read against the repository's code and history. 13 are real but minor and are now `also_valid`, so flagging them is no longer a false alarm. One is a real bug (a delete that addresses a checklist task by a position that can change), so that pull request was not clean: `rn-mattermost-clean-delete-checklist-task` is removed. Seven spots were not real and stay false alarms.
- Scoring. The same file and line listed twice is credited once, so one finding cannot earn two bugs that sit close together. A reply is read as its first array that holds findings, so `[]` or `[1]` in the prose no longer hides or replaces the answer. A line number of infinity no longer crashes the scorer.
- Diffs are split on newlines only. A form feed or Unicode line separator inside a line of code used to count as a line break and shift later line numbers; one full diff (Firefox summarizer) was rebuilt and four of its `also_valid` lines moved up by one.
- Full diffs leave out icons and asset catalogs (`.svg`, `.xcassets`), and the name in an Xcode "Created by" header is replaced with `[name removed]`. Four full diffs were rebuilt; one task (Pocket Casts shuffle) no longer has a full diff because only assets were left.
- Run cards. A card records the bench version the run used, not the one installed when the card is built. A run that stopped early or has fewer attempts than tasks times repeats is marked partial. `figures` skips cards with a different task count.
- Leaderboard. A new bench version with no shared runs yet keeps the last board instead of emptying it, and the page says the figures are self-reported.
- Shared bundles (intake). A bundle must be a JSON object with fields of the right type, numbers must be finite, a lesson must be one line of at most 400 characters, and a judgment must name a changed file of a real clean task. Only known keys are stored. One bad bundle no longer stops the weekly intake, and text from a bundle is cleaned before it is printed or written to a markdown file. `intake --file` stores the file name, not its path.
- Values that reach git. `source.repo`, `source.pr_commit` and `source.fix_commit` must look like `owner/name` and a commit hash, and paths must be relative and not start with `-`; `validate` checks this and the tools refuse otherwise.
- Repository mode. Snapshots drop files that coding agents load as instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/` and the like), so a reviewed app cannot steer the reviewer.
- Lesson ids built from a reviewer's own category word are reduced to a plain slug, and a lesson id that is not a safe file name is refused.
- Licences. New `LICENSES/` folder with the AGPL-3.0, MPL-2.0 and MIT texts and the source projects' notices. One Immich task predates Immich's move to AGPL-3.0 and is now recorded as MIT. `DATA_LICENSE.md` covers `input.full_diff`.
- Workflows. CI runs with read-only permissions; the weekly intake validates and tests its result before it opens a pull request.
- Docs. Limitations now say that one person mined and labelled the tasks with AI assistants, that two of the checking models are also ranked, that the test split shaped the scoring rules, that five random added lines find 34% of bugs (22% with full diffs), and that Claude and Gemini ran through different tools. Task counts are corrected.
- The package version comes from `review_bench/core/__init__.py` only.

Corrections to the docs, 15 December 2026 (no scores, keys or code changed):

- Related work said no benchmark scores AI review of mobile pull requests. That was wrong: Qodo's has 13 and GitHub's ReviewBench at least 3. The page now also covers SWR-Bench, which scored clean pull requests first, and CRBugBench.
- Results show how much the review score depends on low-severity findings, and compare models task by task.
- Limitations name two clean test pull requests that probably contain a real bug, report a check of 72 credited findings, and add a stronger no-model baseline (57% of bugs in diff mode).
- The claim that full diffs cost the Claude models a few points is narrowed: bugs found falls for Opus and Sonnet, and no review score changes by more than chance could explain.
- Implementation Bench is described as a harness preview.

## 0.7 updates

These changes kept scores comparable with 0.7: the bench prompt, scoring and tasks were unchanged.

- New `antigravity/<model>` provider runs Google's Antigravity CLI (`agy`) with your Google sign-in, no API key. Google retired Gemini CLI for personal accounts in June 2026; Antigravity replaces it for Google AI Pro and Ultra plans (Gemini 4 models).
- Each review runs read-only in an empty folder. Antigravity cannot switch its tools off or replace its own system prompt, so the bench prompt goes at the top of the message with one added line telling the model it has no tools; otherwise a blocked tool call ends the turn with no reply.
- The provider runs one review at a time, retries empty replies, and waits for a used-up 5-hour limit to refill instead of failing the run.
- Results now include Gemini 4 Neon (High) on the full test split: review score 72%, the top score so far, just ahead of Claude Sonnet 5.5 (68%).
- The results chart keeps model labels clear of other dots.
- New **time per review**: run cards keep each review's seconds and a `median_review_s` total, shown in the results table, `review-bench report` and the leaderboard. Earlier 0.7 runs were filled in from their logs.
- `claudecode/<model>-<effort>` (for example `claudecode/sonnet-high`) runs Claude at that effort level (`low`, `medium`, `high`, `xhigh` or `max`); a plain model name keeps the CLI's default.
- Results add the four Claude models at high effort (docs/results.md, Effort); scores change by a few points at most. Charts keep one dot per model.
- The Antigravity provider retries a review that runs past 10 minutes once, then scores it as no reply instead of stopping the run.
- Results add Gemini 4 Hydrogen (High): review score 79%, the new top score. It finds slightly fewer bugs than Neon (88%) but raises the fewest false alarms (72% correct approvals), at 35 s per review.
- Published results now run every model at its High setting (Claude at high effort), so model names no longer carry the setting; default-effort Claude runs move to the Effort section. Chart labels show just the model name beside its dot.
- Time per review leaves out the time a runner spends waiting for a used-up quota or a retry pause (`waited_s` in the Antigravity output metadata).

## 0.7.0

Scores are not comparable with 0.6.

- Test split grows from 31 to 72 tasks: 39 bug tasks (11 of them context tasks, scored only with `--context repo`) and 33 clean pull requests, up from 21 and 10. The 41 new tasks are mined from ten apps, including two new sources (Pocket Casts Android and ente). They favour subtler bugs: wrong state updates, stale snapshots, races, leaks, and lines a reviewer can only judge with another file in view.
- 95% ranges for review score, bugs found and clean-PR pass rate, from resampling whole tasks. `review-bench report` shows them, and `review-bench figures --table` prints the README results table with them.
- "Clean-PR pass rate" is renamed to **correct approvals**: the share of clean pull requests where the reviewer raised no false alarm. Run cards keep the `clean_pass_rate` field.
- Every new label had an AI check with Claude Opus; three disagreements were resolved (one also_valid removed, two items confirmed by their own fix commits).

## 0.6.0

Scores are not comparable with 0.5.

- Scoring: only the first five findings can be credited, each for one bug. Reviewers are asked for at most five findings, most important first. This stops a reviewer from scoring by listing many guesses.
- New headline metric, the review score: the harmonic mean of bugs found and clean-PR pass rate. The leaderboard is sorted by it. "Stays quiet on clean PRs" is renamed to clean-PR pass rate.
- Rates with nothing to measure (for example a clean-PR pass rate on a run without clean tasks) are reported as empty instead of 0.
- Run cards record the exact model ids used, and mark runs limited to some samples as partial. Partial and rescored runs are not eligible for the leaderboard.
- Task data: descriptions of mined tasks are now the original commit messages instead of labeller-written summaries, and the per-task "diff trimmed" notes are gone. Every reviewer is told instead that the diff may be partial. The Firefox alert task now has one bug with alternative lines instead of two bugs.
- The three seeded held-out tasks were removed from the public repository: published tasks cannot serve as a held-out check. A private held-out split is planned.
- Test answer keys are frozen within a version. `adjudicate --apply` changes dev tasks only.
- Lesson trials add only the lesson under test and share one base run. Shipped lessons no longer carry run or task ids.
- Shared bundles, lessons and leaderboard input are validated more strictly; the leaderboard takes each person's latest run per model and shows the median across people.
- Repository snapshots for `--context repo` moved to `~/.cache/review-bench/snapshots` and now include the files at the repository root.
- The Claude Code CLI process is stopped when a call times out or is cancelled.

## 0.5.0

- Feedback loop: Lessons refresh after every run; `review-bench trial` keeps a reviewer lesson only if it helps on the dev split; `review-bench share` and a weekly intake merge results, lessons and judgments from all users; the leaderboard is built from shared full test-split runs.
- Onboarding: `doctor`, `init`, `quickstart` and `report`, with settings in `review-bench.toml`.
- Clean tasks and context tasks: Clean pull requests measure false alarms; context tasks run with `--context repo`, where the reviewer reads the repository at the pull request commit.
- Tasks: 58 tasks across six frameworks, from eleven open-source apps; the dev split gains real tasks so lesson trials have signal (split change: scores are not comparable with 0.4).
- Licences: Apache-2.0 for code, CC BY 4.0 for data, third-party notices per source project, and `--exclude-licenses`.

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
