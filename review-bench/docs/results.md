# Results

Full results for bench 0.8, with the earlier bench 0.7 results below. The [README](../README.md#results) shows the headline.

## Diff mode

Results on bench 0.8, test split: 81 diff-mode tasks (40 bugs in 37 pull requests, and 44 clean pull requests, 12 of them with a decoy), three attempts per task. Every model ran at its High setting (high effort for Claude). The labels are checked by models and against later commits, not by people.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement | Time per review |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | 75% (65–84) | 87% (77–95) | 90% | 67% (53–79) | 0.95 | 88% | 31 s |
| Claude Sonnet 5.5 | 75% (65–84) | 94% (87–100) | 97% | 62% (49–75) | 1.06 | 92% | 14 s |
| Gemini 4 Neon | 67% (55–78) | 95% (89–100) | 93% | 52% (39–66) | 1.31 | 88% | 110 s |
| Claude Opus 5.5 | 60% (47–71) | 92% (86–98) | 100% | 45% (32–58) | 1.55 | 90% | 14 s |
| Claude Fable 5.2 | 51% (37–65) | 92% (85–99) | 100% | 36% (23–49) | 1.47 | 87% | 30 s |
| Claude Haiku 5.5 | 21% (11–31) | 79% (68–89) | 77% | 12% (6–20) | 1.98 | 75% | 22 s |

Brackets give a 95% range, found by resampling the tasks 2,000 times (all attempts at a task stay together). Gemini 4 Hydrogen and Sonnet share the top score (75.4% and 74.9% before rounding) with almost the same range, so their order is not settled. Every model reviews the same tasks, so comparing two models task by task says more than comparing their ranges. Done that way, Hydrogen and Sonnet each beat Opus by about 15 points (95% range 5 to 26) and Fable by about 24 (12 to 37); Opus against Fable is not settled (0 to 19). Gemini 4 Neon sits between them: it beats Fable by about 16 (4 to 29) and Haiku, but its gaps to Hydrogen (8, −1 to 19), Sonnet (7, −2 to 17) and Opus (7, −4 to 18) are not settled. After running the models yourself, `review-bench figures --table` prints this table from your run cards. Time per review is the median seconds one review took (Inspect's working time, minus any time the runner spent waiting for a free slot or a used-up quota to refill). It measures the whole route, the CLI, the plan's servers and how busy they were, as well as the model, so the same model may be faster through a paid API.

The Claude models ran through the Claude Code CLI (`claudecode/<model>-high`), and the Gemini models through the Antigravity CLI (`antigravity/gemini-4-hydrogen-high`, `antigravity/gemini-4-neon-high`) with a Google AI plan. The Antigravity runner adds one line to the instructions telling the model it has no tools, because a tool call there ends the reply; the review prompt is otherwise the same. Neon's reviews took the longest, at about two minutes each through Antigravity. More models are coming soon.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against correct approvals for four Claude models, Gemini 4 Hydrogen and Gemini 4 Neon, trimmed diff" src="images/tradeoff-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/buckets-dark.svg">
  <img alt="Heatmap of the share of bugs found per model and kind of bug" src="images/buckets-light.svg" width="100%">
</picture>

Finding bugs and leaving clean code alone pull in different directions. Gemini 4 Neon, Sonnet, Opus and Fable find more than nine bugs in ten, so what separates the models is how often they raise a false alarm on a clean pull request: Gemini 4 Hydrogen passes 67% of them, Sonnet 62%, Neon 52%, Opus 45%, Fable 36% and Haiku 12%. Hydrogen trades bugs for quiet: it finds 87% of the bugs, fewer than any Claude model but Haiku. No model passes more than about 80% of clean pull requests even at the top of its range, which leaves real room to improve.

## Decoys

A decoy is a clean pull request with code that looks wrong at a glance but is correct. The table splits correct approvals (trimmed diff) into the 12 decoys and the 32 ordinary clean pull requests.

| Model | Decoys (12) | Ordinary (32) |
| --- | --- | --- |
| Gemini 4 Hydrogen | 36% | 78% |
| Claude Sonnet 5.5 | 22% | 77% |
| Gemini 4 Neon | 8% | 69% |
| Claude Opus 5.5 | 25% | 52% |
| Claude Fable 5.2 | 17% | 43% |
| Claude Haiku 5.5 | 3% | 16% |

Every model does much worse on decoys. ⚠️ With only 12 of them, one pull request moves a cell by about 8 points, so read the gap between the columns, not the order of the models.

## Severity

Reviewers label each finding low, medium or high. The published score ignores that label, so one low-severity comment fails a clean pull request just as a wrong crash report does. The table re-scores the same saved replies (trimmed diff) after dropping the less severe findings. Nothing was run again.

| Model | Review score as published | Low findings ignored | Only high findings |
| --- | --- | --- | --- |
| Gemini 4 Hydrogen | 75% | 76% | 76% |
| Claude Sonnet 5.5 | 75% | 85% | 69% |
| Gemini 4 Neon | 67% | 74% | 81% |
| Claude Opus 5.5 | 60% | 78% | 68% |
| Claude Fable 5.2 | 51% | 74% | 68% |
| Claude Haiku 5.5 | 21% | 41% | 65% |

The order changes with the rule. Ignoring low findings helps Opus and Fable most, because they label many small comments low. It costs little: Sonnet's bugs found falls from 94% to 92% while its correct approvals rise from 62% to 78%. Counting only high findings brings every model close to a full set of correct approvals, but bugs found drops to between 51% and 73%. Neon keeps the most bugs under that rule (73%), so it scores highest there (81%). With full diffs and low findings ignored, Hydrogen (79%) and Sonnet (78%) stay level.

This comparison was made after the results were known, and the same test tasks were used, so treat it as a warning about the headline score and not as a new ranking. The next version will fix in advance which findings count.

## Full diffs

With `--context full` the reviewer sees the whole pull request instead of the part around each bug, so the bug is mixed in with every other change. Same 81 tasks, three attempts each.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement | Time per review |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | 76% (66–84) | 87% (77–95) | 93% | 67% (54–80) | 0.96 | 88% | 37 s |
| Claude Sonnet 5.5 | 71% (61–80) | 88% (79–96) | 93% | 60% (47–73) | 1.05 | 91% | 16 s |
| Gemini 4 Neon | 67% (54–78) | 91% (83–98) | 93% | 53% (39–67) | 1.28 | 90% | 119 s |
| Claude Opus 5.5 | 57% (45–68) | 82% (72–92) | 87% | 44% (31–57) | 1.44 | 90% | 16 s |
| Claude Fable 5.2 | 45% (31–58) | 91% (83–98) | 97% | 30% (19–43) | 1.42 | 87% | 34 s |
| Claude Haiku 5.5 | 29% (17–40) | 74% (63–85) | 83% | 18% (10–28) | 1.86 | 80% | 26 s |

Gemini 4 Hydrogen's and Gemini 4 Neon's scores barely change, so Hydrogen moves just ahead of Sonnet, though their ranges still overlap. Compared task by task with diff mode, bugs found falls for Opus (10 points, 95% range 2 to 18) and Sonnet (7 points, 2 to 14). No model's review score changes by more than chance could explain: the range of the change includes zero for all six, including Haiku's rise. Neon finds 4 points fewer bugs (−10 to 0). `review-bench figures --table --context full` prints this table from your own run cards.

## By framework

Bugs found per framework, diff mode. The bracket gives the number of bugs in the test split; with this few, one missed bug moves a cell by a large step.

| Model | Android Views (10) | Compose (6) | Flutter (5) | React Native (6) | SwiftUI (4) | UIKit (9) |
| --- | --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | 93% | 83% | 80% | 100% | 83% | 78% |
| Claude Sonnet 5.5 | 100% | 100% | 93% | 100% | 75% | 89% |
| Gemini 4 Neon | 100% | 100% | 87% | 100% | 75% | 96% |
| Claude Opus 5.5 | 90% | 100% | 100% | 94% | 92% | 85% |
| Claude Fable 5.2 | 100% | 100% | 100% | 94% | 75% | 81% |
| Claude Haiku 5.5 | 83% | 89% | 60% | 78% | 83% | 78% |

Bugs found: share of labelled bugs credited to one of the first five findings, at a matching file path and within two lines. Correct approvals: share of clean pull requests with a readable reply and no false alarm. Review score: the harmonic mean of the two. See the [leaderboard](../leaderboard/LEADERBOARD.md) for shared runs.

## Check the numbers

🔎 The twelve run cards behind the bench 0.8 tables are in [data/bench-0.8](data/bench-0.8): one per model and diff size, with the result of every attempt at every task. They hold scores and counts, not the models' replies. From the `review-bench` folder, this rebuilds the main table, ranges included:

```bash
REVIEW_BENCH_RUNS=docs/data/bench-0.8 review-bench figures --table   # add --context full for full diffs
```

The [severity](#severity) table cannot be rebuilt this way, because it needs the severity each model gave each finding, which only the saved replies hold.

## Bench 0.7

Earlier results on bench 0.7, test split: 61 diff-mode tasks (30 bugs in 28 pull requests, and 33 clean pull requests), three attempts per task, High setting. Bench 0.8 added clean pull requests, decoys and full diffs, so these numbers are not directly comparable with the tables above.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement | Time per review |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | 79% (69–88) | 88% (77–97) | 93% | 72% (57–86) | 0.95 | 81% | 35 s |
| Gemini 4 Neon | 72% (58–83) | 90% (79–100) | 89% | 60% (43–76) | 1.29 | 83% | 139 s |
| Claude Sonnet 5.5 | 71% (59–82) | 90% (80–99) | 93% | 59% (43–74) | 1.13 | 85% | 14 s |
| Claude Opus 5.5 | 57% (39–71) | 90% (79–99) | 100% | 41% (25–59) | 1.58 | 86% | 14 s |
| Claude Fable 5.2 | 47% (30–61) | 92% (84–99) | 100% | 31% (18–45) | 1.57 | 78% | 31 s |
| Claude Haiku 5.5 | 27% (13–39) | 79% (67–90) | 81% | 16% (7–26) | 1.97 | 72% | 20 s |

The Gemini models ran through the Antigravity CLI with a Google AI plan. On 0.7, Gemini 4 Hydrogen had the top score, then Gemini 4 Neon and Sonnet, with overlapping ranges.

### Effort

The Claude Code CLI's default effort is lower than High, so on bench 0.7 the four Claude models were also run at the default (`claudecode/<model>`).

| Model | Review score | Bugs found | Correct approvals | False alarms per task | Time per review |
| --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 (default effort) | 68% (54–79) | 89% (77–99) | 55% (39–71) | 1.15 | 11 s |
| Claude Opus 5.5 (default effort) | 58% (43–71) | 88% (77–96) | 43% (28–60) | 1.59 | 11 s |
| Claude Fable 5.2 (default effort) | 49% (32–64) | 92% (83–100) | 33% (19–48) | 1.69 | 18 s |
| Claude Haiku 5.5 (default effort) | 34% (18–48) | 73% (61–86) | 22% (10–36) | 2.02 | 14 s |

Effort changes little here: review scores move by at most 7 points (Haiku, which scores higher at the default) and stay inside their ranges from the High run. High effort adds a few seconds per review.

### With the repository

In `--context repo` mode the reviewer can also read the app's code at the pull request's commit, and the bench 0.7 test split adds 11 context tasks whose bug can only be judged with another file in view (72 tasks in all). These runs used the Claude Code CLI's default effort.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 67% (52–79) | 88% (79–96) | 91% | 54% (37–71) | 1.13 | 84% |
| Claude Opus 5.5 | 58% (43–71) | 87% (77–95) | 91% | 43% (28–60) | 1.33 | 84% |
| Claude Fable 5.2 | 49% (33–63) | 90% (84–96) | 100% | 33% (20–47) | 1.81 | 80% |
| Claude Haiku 5.5 | 39% (23–52) | 73% (61–84) | 82% | 26% (14–40) | 1.64 | 74% |

Reading the repository barely changes the headline. The 11 context tasks were chosen because the bug cannot be judged from the diff alone, though no diff-only run has tested that. With the code to read, models find 78–94% of those bugs, so these tasks test whether a reviewer looks, more than whether it can reason across files. Correct approvals stay the same. The Gemini models have not been run in repository mode yet.
