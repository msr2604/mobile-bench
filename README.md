# Mobile Review Bench

**Can an AI spot what is wrong in a mobile pull request?**

An open benchmark (private for now) for AI code reviewers on mobile apps, across Android and iOS and every major framework: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native.

Each task is a real or seeded PR diff with known problems. The reviewer passes when it finds each problem at the right file and line, without burying it in false alarms.

Sister project: [mobile-implementation-bench](https://github.com/msr2604/mobile-implementation-bench) ("can an AI build or fix a mobile feature?").

## Why this exists

Existing mobile benchmarks test either agents that **use** a phone (Mobile-Bench, MobileAgentBench, AndroidWorld) or agents that **fix bugs** (MobileDev-Bench, Android Bench, SWE-Bench Mobile). As of Nov 2026 we found **no open benchmark for reviewing mobile PRs**, even though review is where AI tools are most widely deployed. See [related work](docs/related-work.md).

## What a reviewer is tested on

Each defect has one **bucket** (scored, shown on the leaderboard) and 1–3 **tags** (for analysis). Tags point to outside standards where one exists: Android vitals, OWASP MASVS, WCAG 2.2. Full list: [docs/taxonomy.md](docs/taxonomy.md).

| Bucket | Example problem |
| --- | --- |
| `correctness` | Off-by-one, wrong state update, a spec'd analytics event dropped |
| `lifecycle_concurrency` | State lost on rotation or process death, disk or network work on the main thread, races |
| `performance_resources` | Needless recomposition / re-render, slow startup, memory leaks, wake locks, huge assets |
| `network_offline_data` | No handling for a lost connection, no timeout, missing database migration, data loss |
| `compatibility` | API used below its minimum OS version, broken on tablets or in dark mode, denied permission not handled |
| `security_privacy` | Secrets in code, insecure storage, health or personal data in logs or analytics |
| `accessibility` | Icon button with no label, tiny touch target, text that clips at large font sizes |
| `localization` | Hard-coded user-facing strings, broken plurals, right-to-left layout issues |

Not scored: style, naming and architecture opinions. Comments like these count as noise.

## Coverage

| Framework | Android | iOS | Sample tasks today |
| --- | --- | --- | --- |
| `compose` | ✓ | | 4 |
| `android_views` | ✓ | | 0 |
| `swiftui` | | ✓ | 3 |
| `uikit` | | ✓ | 1 |
| `flutter` | ✓ | ✓ | 2 |
| `react_native` | ✓ | ✓ | 2 |

Version 1 target: **~50 tasks per framework (about 300)**, a mix of mined (real history) and seeded (planted) defects. Each answer comes from the real fix commit or the planted change, checked by an AI pass and a blind re-check a week later ([labelling protocol](docs/task-collection.md#labelling-protocol)).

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
