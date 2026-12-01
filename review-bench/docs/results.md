# Results

Full results for the current bench version. The [README](../README.md#results) shows the headline.

## Diff mode

Results on bench 0.7, test split: 61 diff-mode tasks (30 bugs in 28 pull requests, and 33 clean pull requests), three attempts per task. The labels are still drafts.

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 68% (54–79) | 89% (77–99) | 89% | 55% (39–71) | 1.15 | 85% |
| Claude Opus 5.5 | 58% (43–71) | 88% (77–96) | 96% | 43% (28–60) | 1.59 | 81% |
| Claude Fable 5.2 | 49% (32–64) | 92% (83–100) | 100% | 33% (19–48) | 1.69 | 77% |
| Claude Haiku 5.5 | 34% (18–48) | 73% (61–86) | 74% | 22% (10–36) | 2.02 | 65% |

Brackets give a 95% range, found by resampling the tasks 2,000 times (all attempts at a task stay together). Sonnet leads; Opus, Fable and Haiku follow in that order, though neighbouring models' ranges still overlap. Reproduce the table with `review-bench figures --table`.

All four models ran through the Claude Code CLI (`claudecode/<model>`). Results for more models, including other providers, are coming soon.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against correct approvals for four Claude models" src="images/tradeoff-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/buckets-dark.svg">
  <img alt="Heatmap of the share of bugs found per model and kind of bug" src="images/buckets-light.svg" width="100%">
</picture>

Finding bugs and leaving clean code alone pull in different directions. The top three models find about nine bugs in ten, so what separates them is how often they raise a false alarm on a clean pull request: Sonnet passes about half of them, Fable a third. No model passes more than about 70% of clean pull requests even at the top of its range, which leaves real room to improve.

## With the repository

In `--context repo` mode the reviewer can also read the app's code at the pull request's commit, and the test split adds 11 context tasks whose bug can only be judged with another file in view (72 tasks in all).

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 67% (52–79) | 88% (79–96) | 91% | 54% (37–71) | 1.13 | 84% |
| Claude Opus 5.5 | 58% (43–71) | 87% (77–95) | 91% | 43% (28–60) | 1.33 | 84% |
| Claude Fable 5.2 | 49% (33–63) | 90% (84–96) | 100% | 33% (20–47) | 1.81 | 80% |
| Claude Haiku 5.5 | 39% (23–52) | 73% (61–84) | 82% | 26% (14–40) | 1.64 | 74% |

Reading the repository barely changes the headline. On the 11 context tasks, models find nothing from the diff alone (by design) but 78–94% once they can read the code, so these tasks test whether a reviewer looks, more than whether it can reason across files. Correct approvalss stay the same.

## By framework

Bugs found per framework. The bracket gives the number of bugs in the test split; with this few, one missed bug moves a cell by a large step.

| Model | Android Views (8) | Compose (4) | Flutter (3) | React Native (4) | SwiftUI (4) | UIKit (7) |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 100% | 100% | 67% | 100% | 75% | 81% |
| Claude Opus 5.5 | 88% | 100% | 89% | 92% | 92% | 76% |
| Claude Fable 5.2 | 96% | 100% | 100% | 100% | 75% | 86% |
| Claude Haiku 5.5 | 75% | 92% | 56% | 75% | 75% | 67% |

Bugs found: share of labelled bugs credited to one of the first five findings, at a matching file path and within two lines. Correct approvals: share of clean pull requests with a readable reply and no false alarm. Review score: the harmonic mean of the two. See the [leaderboard](../leaderboard/LEADERBOARD.md) for shared runs.
