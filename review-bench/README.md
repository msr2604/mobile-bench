# Review Bench

A benchmark for AI code review of mobile pull requests on Android, iOS, Flutter and React Native.

[![CI](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml)
[![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)](DATA_LICENSE.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

> **Status: work in progress.** The task set is small and its labels are still drafts. Results for more models, including models from other providers, are coming soon.

Review Bench asks an AI reviewer to review real mobile pull requests and checks two things: whether it points to the bug at the right file and line, and whether it leaves clean pull requests alone. Most tasks come from bugs that were later fixed in open-source apps (Wikipedia, Firefox, Thunderbird, DuckDuckGo, Bluesky, Immich and others), and each of their answer keys names the commit that fixed the bug.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/example-dark.svg">
  <img alt="A real bug from DuckDuckGo Android that lived about seven years: the reviewer flags the line that loads an untrusted fallback URL" src="docs/images/example-light.svg" width="100%">
</picture>

*An example task. This bug shipped in DuckDuckGo's Android browser and stayed for about seven years; the reviewer found it from the pull request alone.*

## What it covers

The benchmark has 96 tasks across six UI frameworks: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native. Of these, 80 are mined from 13 open-source apps (45 pull requests that introduced a bug and 35 clean pull requests) and 16 are seeded, with a planted bug in synthetic code.

Clean pull requests matter as much as bugs. A reviewer that comments on everything finds every bug but is ignored in practice, so the benchmark reports a clean-PR pass rate next to the share of bugs found, and ranks models by a review score that needs both.

Eleven tasks need code outside the diff. In `--context repo` mode the reviewer can read the repository at the pull request's commit (currently for `claudecode/` models only).

The harness is built on [Inspect AI](https://inspect.aisi.org.uk), so it runs against OpenAI, Google, Anthropic, OpenRouter and other providers. Claude Code users can run `claudecode/<model>` with their Claude login instead of an API key.

## Quickstart

```bash
git clone https://github.com/msr2604/mobile-bench && cd mobile-bench/review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+

review-bench doctor       # checks your setup and says how to fix what is missing
review-bench init         # picks your model and writes review-bench.toml
review-bench quickstart   # one real bug per framework plus two clean PRs, about a minute
review-bench report       # what the reviewer caught, what it missed, how noisy it was
```

To run the full test split, draw the charts below from your own runs, and share the result:

```bash
review-bench run --split test     # 61 tasks, 3 attempts each
review-bench figures              # writes the charts to docs/images
review-bench share --submit       # sends your run to the leaderboard
```

## Results

Results on bench 0.7, test split: 61 diff-mode tasks (30 bugs in 28 pull requests, and 33 clean pull requests), three attempts per task. The labels are still drafts.

| Model | Review score | Bugs found | Serious bugs found | Clean-PR pass rate | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 68% (54–79) | 89% (77–99) | 89% | 55% (39–71) | 1.15 | 85% |
| Claude Opus 5.5 | 58% (43–71) | 88% (77–96) | 96% | 43% (28–60) | 1.59 | 81% |
| Claude Fable 5.2 | 49% (32–64) | 92% (83–100) | 100% | 33% (19–48) | 1.69 | 77% |
| Claude Haiku 5.5 | 34% (18–48) | 73% (61–86) | 74% | 22% (10–36) | 2.02 | 65% |

Brackets give a 95% range, found by resampling the tasks 2,000 times (all attempts at a task stay together). Sonnet leads; Opus, Fable and Haiku follow in that order, though neighbouring models' ranges still overlap. Reproduce the table with `review-bench figures --table`.

All four models ran through the Claude Code CLI (`claudecode/<model>`). Results for more models, including other providers, are coming soon.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against clean-PR pass rate for four Claude models" src="docs/images/tradeoff-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/buckets-dark.svg">
  <img alt="Heatmap of the share of bugs found per model and kind of bug" src="docs/images/buckets-light.svg" width="100%">
</picture>

Finding bugs and leaving clean code alone pull in different directions. The top three models find about nine bugs in ten, so what separates them is how often they raise a false alarm on a clean pull request: Sonnet passes about half of them, Fable a third. No model passes more than about 70% of clean pull requests even at the top of its range, which leaves real room to improve.

### With the repository

In `--context repo` mode the reviewer can also read the app's code at the pull request's commit, and the test split adds 11 context tasks whose bug can only be judged with another file in view (72 tasks in all).

| Model | Review score | Bugs found | Serious bugs found | Clean-PR pass rate | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 67% (52–79) | 88% (79–96) | 91% | 54% (37–71) | 1.13 | 84% |
| Claude Opus 5.5 | 58% (43–71) | 87% (77–95) | 91% | 43% (28–60) | 1.33 | 84% |
| Claude Fable 5.2 | 49% (33–63) | 90% (84–96) | 100% | 33% (20–47) | 1.81 | 80% |
| Claude Haiku 5.5 | 39% (23–52) | 73% (61–84) | 82% | 26% (14–40) | 1.64 | 74% |

Reading the repository barely changes the headline. On the 11 context tasks, models find nothing from the diff alone (by design) but 78–94% once they can read the code, so these tasks test whether a reviewer looks, more than whether it can reason across files. Clean-PR pass rates stay the same.

### By framework

Bugs found per framework. The bracket gives the number of bugs in the test split; with this few, one missed bug moves a cell by a large step.

| Model | Android Views (8) | Compose (4) | Flutter (3) | React Native (4) | SwiftUI (4) | UIKit (7) |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 100% | 100% | 67% | 100% | 75% | 81% |
| Claude Opus 5.5 | 88% | 100% | 89% | 92% | 92% | 76% |
| Claude Fable 5.2 | 96% | 100% | 100% | 100% | 75% | 86% |
| Claude Haiku 5.5 | 75% | 92% | 56% | 75% | 75% | 67% |

Bugs found: share of labelled bugs credited to one of the first five findings, at a matching file path and within two lines. Clean-PR pass rate: share of clean pull requests with a readable reply and no false alarm. Review score: the harmonic mean of the two. See the [leaderboard](leaderboard/LEADERBOARD.md) for shared runs.

## How it works

The reviewer receives the pull request title, its description and the diff, with new-file line numbers. It replies with at most five findings, most important first, each with a file, line, category, severity and one-sentence reason.

Scoring is per task:

- A bug counts as found when one of the first five findings names a matching file path and a line within two lines of the labelled line (or of another line the key accepts for the same bug). Each finding can be credited for one bug only.
- Any finding that matches neither a bug nor a problem the key accepts as real (`also_valid`) is a false alarm. Style, naming and architecture opinions are false alarms.
- A clean task passes when the reply parses and has no false alarm.
- Bucket agreement is the share of found bugs where the reviewer chose the same bucket as the key. It does not affect whether a bug counts as found.

Each task runs three times by default, and run cards record which tasks changed outcome between attempts.

Every bug has one of eight buckets, refined by tags that map to Android vitals, OWASP MASVS and WCAG 2.2 ([taxonomy](docs/taxonomy.md)):

| Bucket | Example |
| --- | --- |
| `correctness` | Off-by-one, wrong state update, a specified analytics event dropped |
| `lifecycle_concurrency` | State lost on rotation or process death, work on the main thread, races |
| `performance_resources` | Needless recomposition or re-render, slow startup, memory leaks, wake locks |
| `network_offline_data` | No handling of a lost connection, missing database migration, data loss |
| `compatibility` | API used below its minimum OS version, broken on tablets or in dark mode |
| `security_privacy` | Secrets in code, insecure storage, personal data in logs |
| `accessibility` | Icon button without a label, small touch target, text that clips at large sizes |
| `localization` | Hard-coded strings, broken plurals, right-to-left layout issues |

The test split covers five of these buckets. Accessibility and localization bugs are only in seeded dev tasks so far, and no task covers compatibility yet.

## Running the benchmark

```bash
review-bench run --split test                         # all frameworks
review-bench run --split test --packs compose,swiftui # selected frameworks
review-bench run --split test --platform ios          # SwiftUI, UIKit, Flutter and React Native on iOS
review-bench run --split test --context repo          # the reviewer may read the repository (claudecode/ models)
review-bench run --split test --exclude-licenses AGPL-3.0,MPL-2.0   # permissively licensed tasks only
review-bench run --model openrouter/<provider>/<model> --split test
```

Each run writes a run card to `runs/` with scores and counts, and refreshes the locally proposed lessons. You can also call Inspect directly with `inspect eval review_bench/runner/inspect_task.py -T split=test --model <model>` and then build a run card with `review-bench card <log>`.

Settings that change where files go: `CLAUDE_BIN` points to the Claude Code CLI, and `REVIEW_BENCH_SNAPSHOTS` sets where repository snapshots for `--context repo` are cached (default `~/.cache/review-bench/snapshots`).

## Limitations

- The test split has 19 bugs and 10 clean pull requests. Some frameworks have only one or two test bugs, so per-framework and per-bucket numbers are indicative only.
- Labels are drafts. Every mined answer key traces to a fix commit and has been checked by an AI model, but none has had its second, independent human review yet.
- The test split was used while the scoring rules were developed up to version 0.5. From 0.6 its answer keys are frozen: changes to them need a new bench version and fresh runs.
- The source repositories are public, so models may have seen the code or the fixes during training.
- There is no private held-out split yet.

## Documentation

| Topic | Page |
| --- | --- |
| How tasks are found, built and labelled | [docs/task-collection.md](docs/task-collection.md) |
| Buckets, tags and why they were chosen | [docs/taxonomy.md](docs/taxonomy.md) |
| How the benchmark learns from use | [docs/learning-loop.md](docs/learning-loop.md) |
| Modules, file formats and extending the code | [docs/architecture.md](docs/architecture.md) |
| Source projects | [docs/sources.md](docs/sources.md) |
| Related benchmarks and tools | [docs/related-work.md](docs/related-work.md) |
| Plans | [ROADMAP.md](ROADMAP.md) |

## Contributing

Sharing a run takes two minutes. New tasks from real bugs are the most useful contribution, especially for Compose, SwiftUI and the buckets the test split does not cover yet. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Citation

```bibtex
@software{raut2026mobilebench,
  author = {Raut, Mayuresh},
  title  = {Mobile Bench: benchmarks for AI on mobile engineering work},
  year   = {2026},
  url    = {https://github.com/msr2604/mobile-bench}
}
```

## License

Code is licensed under [Apache-2.0](LICENSE). Seeded tasks, answer keys, labels, lessons and documentation are licensed under CC BY 4.0. Code excerpts from open-source apps inside mined tasks keep their original licences (Apache-2.0, MIT, MPL-2.0 and AGPL-3.0); see [DATA_LICENSE.md](DATA_LICENSE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). To use only permissively licensed tasks, pass `--exclude-licenses AGPL-3.0,MPL-2.0`.

## Acknowledgements

Mined tasks build on the work of the open-source projects listed in [docs/sources.md](docs/sources.md). The harness is built on [Inspect AI](https://inspect.aisi.org.uk) from the UK AI Security Institute.
