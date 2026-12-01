# Roadmap

Mobile Review Bench measures how well AI reviewers catch real problems in mobile pull requests, and how often they raise false alarms, across Android, iOS, Flutter and React Native. This page lists what exists, what comes next, and what is out of scope. Suggestions are welcome as issues.

## Done

- **Six framework packs**: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native.
- **Three task types**: defect tasks (real and seeded bugs), clean tasks (no known defect; measures false alarms) and context tasks (the bug needs the surrounding repository to see).
- **Real tasks from real history**: bugs mined from fix commits in eleven open-source apps, each checked against its fix commit.
- **Scoring**: a defect is found at the right file and line (±2) whatever bucket the reviewer gives it; bucket agreement, clean pass rate, false alarms per task, high-severity recall and stability over repeats are reported separately.
- **Repository-context mode** (`--context repo`) for reviewers that read beyond the diff.
- **Feedback loop**: lessons from every run, lesson trials, sharing, and a weekly intake that merges contributions.
- **Onboarding**: `doctor`, `init`, `quickstart` and `report`.

## Next (v1)

| Goal | Done when |
| --- | --- |
| About 50 tasks per framework (about 300), roughly 60% mined and 40% seeded, plus clean tasks in every pack | Every pack has at least 40 defect tasks and 8 clean tasks |
| Every label accepted under the [labelling protocol](docs/task-collection.md#labelling-protocol) | No `draft` labels in the test split |
| Baselines across model families and review tools | The leaderboard compares at least five reviewers from at least three providers |
| Public release | Repository, dataset on Hugging Face, leaderboard and a technical report |

## Later

- More context tasks and context mode for every model provider, not only the Claude Code CLI.
- Screenshot-based accessibility tasks.
- A sister benchmark for implementing and fixing mobile features.

## Out of scope

- Style, naming and architecture opinions: they have no checkable answer.
- Building or running apps on devices: the bench reads diffs (and, in context mode, source files) only.

## Metrics

| Metric | Meaning |
| --- | --- |
| Bugs found (recall) | Share of labelled defects with a finding at the right file and line (±2) |
| Serious bugs found | The same, high-severity defects only |
| Stays quiet on clean PRs | Share of clean tasks with no finding outside `also_valid` |
| False alarms per task | Findings that match no defect and no `also_valid` item |
| Bucket agreement | Share of found defects filed under the key's bucket |
| Stability | Recall per repeat, and tasks whose outcome changes between repeats |

All metrics are reported per framework and per bucket, and runs with repository access (`--context repo`) are reported apart from diff-only runs.

## Risks

| Risk | Mitigation |
| --- | --- |
| Labels are subjective | Answer keys come only from fix commits or planted changes, then an AI check and a blind re-check; agreement rates are published; corrections are taken as issues |
| Models have seen the code in training | Prefer recent fixes; keep a private held-out split |
| Some buckets are rare in history | Seed tasks for those buckets |
| Licences of source projects | Short excerpts, licence and attribution per task, [third-party notices](THIRD_PARTY_NOTICES.md), and `--exclude-licenses` |
