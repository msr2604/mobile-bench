# Roadmap

Review Bench is a work in progress. This page records what exists today, what is planned for version 1, and what is out of scope. Suggestions are welcome as issues.

## Current state (0.8)

- Six framework packs: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native.
- 116 tasks: 54 mined bugs and 46 clean pull requests (12 with a decoy) from 13 open-source apps, and 16 seeded bugs. Eleven mined tasks need repository context.
- Scoring by file and line, with the first five findings credited one bug each, correct approvals on clean pull requests, and a review score that combines the two.
- Whole-PR diffs (`--context full`) and repository-context mode (`--context repo`, for `claudecode/` models).
- A feedback loop: lessons proposed from runs, lesson trials on the dev split, sharing, and a weekly intake of shared results.
- Onboarding commands: `doctor`, `init`, `quickstart` and `report`.
- Bench 0.8 results for four Claude models, Gemini 4 Hydrogen and Gemini 4 Neon, on trimmed and full diffs, with 95% ranges.

## Next version (0.9)

- Decide in advance which findings count against a clean pull request, and report scores at more than one severity cut-off.
- Correct the labels listed in the README's limitations, using later fix commits and checks by more than one model family.
- Pick clean and bug pull requests by the same wording and size rules, and report how often each group uses words such as "fix".
- Add the no-model baseline to the results.
- Record the date of each pull request and fix.
- Mark each bug as mobile-specific or general.

## Version 1

| Goal | Done when |
| --- | --- |
| About 50 tasks per framework, roughly 60% mined and 40% seeded, with clean tasks in every pack | Every pack has at least 40 bug tasks and 8 clean tasks |
| Test-split coverage of every bucket | Each of the eight buckets has at least 5 test bugs |
| Labels reviewed under the [labelling protocol](docs/task-collection.md#labelling-protocol) | No `draft` labels in the test split |
| Baselines across model families and review tools | The leaderboard compares at least five reviewers from at least three providers |
| A private held-out split | Held-out tasks are kept outside the public repository and scored on request |
| Public release | Repository, dataset on Hugging Face, leaderboard and a technical report |

## Later

- More context tasks, and context mode for every model provider.
- Accessibility tasks based on screenshots.

## Out of scope

- Style, naming and architecture opinions, which have no checkable answer.
- Building or running apps on devices. The benchmark reads diffs and, in context mode, source files.

## Metrics

| Metric | Meaning | Reported by |
| --- | --- | --- |
| Bugs found | Share of labelled bugs credited to one of the first five findings (matching path, line within ±2) | Run, framework, bucket |
| Serious bugs found | The same, for high-severity bugs | Run |
| Correct approvals | Share of clean tasks with a readable reply and no false alarm | Run |
| Review score | Harmonic mean of bugs found and correct approvals | Run |
| False alarms per task | Findings that match no bug and no `also_valid` item | Run, framework |
| Bucket agreement | Share of found bugs where the reviewer chose the key's bucket | Run |
| Stability | Bugs found per repeat, and tasks whose outcome changes between repeats | Run |

Runs with repository access (`--context repo`) are reported separately from diff-only runs.

## Risks

| Risk | Mitigation |
| --- | --- |
| Labels are subjective | Answer keys come only from fix commits or planted changes. Each mined key has an AI check against its fix commit; a second model labels it again without seeing the key. Clean labels are checked against later commits in the same repository. Corrections are welcome as issues |
| Models may have seen the code in training | Prefer recent fixes, and add a private held-out split |
| The test split shaped the scoring rules | Its answer keys are frozen from 0.6; changes need a new bench version and fresh runs |
| Some buckets are rare in history | Seed tasks for those buckets |
| Licences of source projects | Short excerpts, licence and attribution per task, [third-party notices](THIRD_PARTY_NOTICES.md), and `--exclude-licenses` |
