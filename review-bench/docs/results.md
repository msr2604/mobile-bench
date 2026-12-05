# Results

Full results for bench 0.7. Bench 0.8 (more clean pull requests, decoys and full diffs) has not been run yet. The [README](../README.md#results) shows the headline.

## Diff mode

Results on bench 0.7, test split: 61 diff-mode tasks (30 bugs in 28 pull requests, and 33 clean pull requests), three attempts per task. Every model ran at its High setting (high effort for Claude). The labels are checked by models, not yet by a second person.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement | Time per review |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | 79% (69–88) | 88% (77–97) | 93% | 72% (57–86) | 0.95 | 81% | 35 s |
| Gemini 4 Neon | 72% (58–83) | 90% (79–100) | 89% | 60% (43–76) | 1.29 | 83% | 139 s |
| Claude Sonnet 5.5 | 71% (59–82) | 90% (80–99) | 93% | 59% (43–74) | 1.13 | 85% | 14 s |
| Claude Opus 5.5 | 57% (39–71) | 90% (79–99) | 100% | 41% (25–59) | 1.58 | 86% | 14 s |
| Claude Fable 5.2 | 47% (30–61) | 92% (84–99) | 100% | 31% (18–45) | 1.57 | 78% | 31 s |
| Claude Haiku 5.5 | 27% (13–39) | 79% (67–90) | 81% | 16% (7–26) | 1.97 | 72% | 20 s |

Brackets give a 95% range, found by resampling the tasks 2,000 times (all attempts at a task stay together). Gemini 4 Hydrogen has the top score, then Gemini 4 Neon and Sonnet; the three ranges overlap, so their order is not settled and could change with more tasks. Opus, Fable and Haiku follow, and neighbouring models' ranges overlap. Reproduce the table with `review-bench figures --table`. Time per review is the median seconds one review took (Inspect's working time, minus any time the runner spent waiting for a free slot or a used-up quota to refill). It measures the whole route, the CLI, the plan's servers and how busy they were, as well as the model, so the same model may be faster through a paid API.

The Claude models ran through the Claude Code CLI (`claudecode/<model>-high`), and the Gemini models through the Antigravity CLI (`antigravity/gemini-4-neon-high`, `antigravity/gemini-4-hydrogen-high`) with a Google AI plan. The Antigravity runner adds one line to the instructions telling the model it has no tools, because a tool call there ends the reply; the review prompt is otherwise the same. More models are coming soon.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against correct approvals for four Claude models and two Gemini models" src="images/tradeoff-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/buckets-dark.svg">
  <img alt="Heatmap of the share of bugs found per model and kind of bug" src="images/buckets-light.svg" width="100%">
</picture>

Finding bugs and leaving clean code alone pull in different directions. The top four models find about nine bugs in ten, so what separates them is how often they raise a false alarm on a clean pull request: Gemini 4 Hydrogen passes 72% of them, Gemini 4 Neon and Sonnet about 60%, Fable under a third. No model passes more than about 86% of clean pull requests even at the top of its range, which leaves real room to improve.

## Effort

The table above runs every model at High. The Claude Code CLI's default effort is lower, so the four Claude models were also run at the default (`claudecode/<model>`).

| Model | Review score | Bugs found | Correct approvals | False alarms per task | Time per review |
| --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 (default effort) | 68% (54–79) | 89% (77–99) | 55% (39–71) | 1.15 | 11 s |
| Claude Opus 5.5 (default effort) | 58% (43–71) | 88% (77–96) | 43% (28–60) | 1.59 | 11 s |
| Claude Fable 5.2 (default effort) | 49% (32–64) | 92% (83–100) | 33% (19–48) | 1.69 | 18 s |
| Claude Haiku 5.5 (default effort) | 34% (18–48) | 73% (61–86) | 22% (10–36) | 2.02 | 14 s |

Effort changes little: every review score moves by a few points and stays well inside its range from the High run. High effort adds a few seconds per review.

## With the repository

In `--context repo` mode the reviewer can also read the app's code at the pull request's commit, and the test split adds 11 context tasks whose bug can only be judged with another file in view (72 tasks in all). These runs used the Claude Code CLI's default effort.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 67% (52–79) | 88% (79–96) | 91% | 54% (37–71) | 1.13 | 84% |
| Claude Opus 5.5 | 58% (43–71) | 87% (77–95) | 91% | 43% (28–60) | 1.33 | 84% |
| Claude Fable 5.2 | 49% (33–63) | 90% (84–96) | 100% | 33% (20–47) | 1.81 | 80% |
| Claude Haiku 5.5 | 39% (23–52) | 73% (61–84) | 82% | 26% (14–40) | 1.64 | 74% |

Reading the repository barely changes the headline. On the 11 context tasks, models find nothing from the diff alone (by design) but 78–94% once they can read the code, so these tasks test whether a reviewer looks, more than whether it can reason across files. Correct approvals stay the same. The Gemini models have not been run in repository mode yet.

## By framework

Bugs found per framework. The bracket gives the number of bugs in the test split; with this few, one missed bug moves a cell by a large step.

| Model | Android Views (8) | Compose (4) | Flutter (3) | React Native (4) | SwiftUI (4) | UIKit (7) |
| --- | --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | 96% | 100% | 78% | 100% | 75% | 76% |
| Gemini 4 Neon | 100% | 100% | 67% | 100% | 75% | 86% |
| Claude Sonnet 5.5 | 96% | 100% | 78% | 100% | 75% | 86% |
| Claude Opus 5.5 | 92% | 100% | 100% | 100% | 92% | 71% |
| Claude Fable 5.2 | 100% | 100% | 100% | 92% | 75% | 86% |
| Claude Haiku 5.5 | 96% | 75% | 67% | 75% | 83% | 67% |

Bugs found: share of labelled bugs credited to one of the first five findings, at a matching file path and within two lines. Correct approvals: share of clean pull requests with a readable reply and no false alarm. Review score: the harmonic mean of the two. See the [leaderboard](../leaderboard/LEADERBOARD.md) for shared runs.
