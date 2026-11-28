# Mobile Review Bench

**Can an AI spot what is wrong in a mobile pull request?**

An open benchmark (private for now) for AI code reviewers on mobile apps, across Android and iOS and every major framework: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native.

Each task is a real or seeded PR diff with known problems. The reviewer passes when it finds each problem at the right file and line, without burying it in false alarms.

Sister project: [mobile-implementation-bench](https://github.com/msr2604/mobile-implementation-bench) ("can an AI build or fix a mobile feature?").

## Why this exists

Existing mobile benchmarks test either agents that **use** a phone (Mobile-Bench, MobileAgentBench, AndroidWorld) or agents that **fix bugs** (MobileDev-Bench, Android Bench, SWE-Bench Mobile). As of Nov 2026 we found **no open benchmark for reviewing mobile PRs**, even though review is where AI tools are most widely deployed. See [related work](docs/related-work.md).

## What a reviewer is tested on

| Category | Example problem |
| --- | --- |
| `accessibility` | Icon button with no label; text that clips at large font sizes |
| `privacy` | Health or personal data in logs, analytics or unencrypted storage |
| `security` | Secrets in code, insecure network config, weak auth handling |
| `localization` | Hard-coded user-facing strings, broken plurals, RTL issues |
| `analytics` | A spec'd analytics event removed or renamed |
| `performance_size` | Huge assets, work on the main thread, needless recomposition / re-render |
| `correctness` | Logic bugs: off-by-one, wrong state handling, race conditions |

## Coverage

| Framework | Android | iOS | Sample tasks today |
| --- | --- | --- | --- |
| `compose` | ✓ | | 4 |
| `android_views` | ✓ | | 0 |
| `swiftui` | | ✓ | 3 |
| `uikit` | | ✓ | 1 |
| `flutter` | ✓ | ✓ | 2 |
| `react_native` | ✓ | ✓ | 2 |

Version 1 target: **~50 tasks per framework (about 300)**, a mix of mined (real history) and seeded (planted) defects, each labelled by two people.

## Layout

```
tasks/<framework>.jsonl      # one task per line
schema/task.schema.json      # task format
review_bench/                # loader, validator, Inspect AI task + scorer
scripts/validate_tasks.py    # run in CI
scripts/mine_fix_commits.py  # find candidate "fix" commits in a cloned app repo
docs/                        # plan, task collection + labelling, candidate repos, related work
```

## Quick start

```bash
python3 scripts/validate_tasks.py                      # no installs needed
python3 -m venv .venv && source .venv/bin/activate && pip install -e .
inspect eval review_bench/task.py --model anthropic/claude-sonnet-5-5
inspect eval review_bench/task.py -T framework=flutter --model anthropic/claude-sonnet-5-5
```

## Status

Early scaffold: schema, 12 seeded sample tasks, scorer, miner script and plan. No task has been run against a model yet. See [docs/plan.md](docs/plan.md).

## Rules

- Only code from open-source repos whose licence allows it; every task records its source repo and licence.
- Seeded tasks use synthetic data only; no real personal or health data, ever.
- Test split is never used for prompt tuning. Held-out tasks stay private even after public release.
