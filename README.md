# Mobile Review Bench

A benchmark for AI code review of mobile pull requests on Android, iOS, Flutter and React Native.

[![CI](https://github.com/msr2604/mobile-review-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-review-bench/actions/workflows/ci.yml)
[![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)](DATA_LICENSE.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

> **Status: work in progress.** The task set is small and its labels are still drafts. Results for more models, including models from other providers, are coming soon.

Mobile Review Bench asks an AI reviewer to review real mobile pull requests and checks two things: whether it points to the bug at the right file and line, and whether it leaves clean pull requests alone. Most tasks come from bugs that were later fixed in open-source apps (Wikipedia, Firefox, Thunderbird, DuckDuckGo, Bluesky, Immich and others), and each of their answer keys names the commit that fixed the bug.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/example-dark.svg">
  <img alt="A real bug from DuckDuckGo Android that lived about seven years: the reviewer flags the line that loads an untrusted fallback URL" src="docs/images/example-light.svg" width="100%">
</picture>

*An example task. This bug shipped in DuckDuckGo's Android browser and stayed for about seven years; the reviewer found it from the pull request alone.*

## What it covers

The benchmark has 55 tasks across six UI frameworks: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native. Of these, 39 are mined from 11 open-source apps (27 pull requests that introduced a bug and 12 clean pull requests) and 16 are seeded, with a planted bug in synthetic code.

Clean pull requests matter as much as bugs. A reviewer that comments on everything finds every bug but is ignored in practice, so the benchmark reports a clean-PR pass rate next to the share of bugs found, and ranks models by a review score that needs both.

Two tasks need code outside the diff. In `--context repo` mode the reviewer can read the repository at the pull request's commit (currently for `claudecode/` models only).

The harness is built on [Inspect AI](https://inspect.aisi.org.uk), so it runs against OpenAI, Google, Anthropic, OpenRouter and other providers. Claude Code users can run `claudecode/<model>` with their Claude login instead of an API key.

## Quickstart

```bash
git clone https://github.com/msr2604/mobile-review-bench && cd mobile-review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+

review-bench doctor       # checks your setup and says how to fix what is missing
review-bench init         # picks your model and writes review-bench.toml
review-bench quickstart   # one real bug per framework plus two clean PRs, about a minute
review-bench report       # what the reviewer caught, what it missed, how noisy it was
```

To run the full test split, draw the charts below from your own runs, and share the result:

```bash
review-bench run --split test     # 29 tasks, 3 attempts each
review-bench figures              # writes the charts to docs/images
review-bench share --submit       # sends your run to the leaderboard
```

## Results

Results on bench 0.6, test split: 29 diff-mode tasks (19 bugs in 19 pull requests, and 10 clean pull requests), three attempts per task. These are early numbers: the task set is small and the labels are drafts.

| Model | Review score | Bugs found | Serious bugs found | Clean-PR pass rate | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 83% | 91% | 88% | 77% | 1.15 | 79% |
| Claude Opus 5.5 | 80% | 93% | 100% | 70% | 1.46 | 75% |
| Claude Fable 5.2 | 60% | 98% | 100% | 43% | 1.68 | 71% |
| Claude Haiku 5.5 | 28% | 86% | 83% | 17% | 2.06 | 61% |

All four models ran through the Claude Code CLI (`claudecode/<model>`). Results for more models, including other providers, are coming soon.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against clean-PR pass rate for four Claude models" src="docs/images/tradeoff-light.svg" width="100%">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/buckets-dark.svg">
  <img alt="Heatmap of the share of bugs found per model and kind of bug" src="docs/images/buckets-light.svg" width="100%">
</picture>

Finding bugs and leaving clean code alone pull in different directions. Fable finds almost every bug but raises a false alarm on more than half of the clean pull requests. Sonnet and Opus balance the two best, and Haiku flags nearly every clean pull request. With only ten clean tasks, the clean-PR pass rate is the least stable number here: Fable passed 77% of them on bench 0.5 and 43% on 0.6, after task descriptions changed to the original commit messages, which give the reviewer less context on some clean pull requests.

### By framework

Bugs found per framework. The bracket gives the number of bugs in the test split; with this few, one missed bug moves a cell by a large step.

| Model | Android Views (5) | Compose (1) | Flutter (3) | React Native (3) | SwiftUI (2) | UIKit (5) |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Sonnet 5.5 | 100% | 100% | 67% | 100% | 100% | 87% |
| Claude Opus 5.5 | 93% | 100% | 100% | 100% | 100% | 80% |
| Claude Fable 5.2 | 100% | 100% | 100% | 100% | 100% | 93% |
| Claude Haiku 5.5 | 93% | 100% | 67% | 78% | 100% | 87% |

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
@software{raut2026mobilereviewbench,
  author = {Raut, Mayuresh},
  title  = {Mobile Review Bench: a benchmark for AI code review of mobile pull requests},
  year   = {2026},
  url    = {https://github.com/msr2604/mobile-review-bench}
}
```

## License

Code is licensed under [Apache-2.0](LICENSE). Seeded tasks, answer keys, labels, lessons and documentation are licensed under CC BY 4.0. Code excerpts from open-source apps inside mined tasks keep their original licences (Apache-2.0, MIT, MPL-2.0 and AGPL-3.0); see [DATA_LICENSE.md](DATA_LICENSE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). To use only permissively licensed tasks, pass `--exclude-licenses AGPL-3.0,MPL-2.0`.

## Acknowledgements

Mined tasks build on the work of the open-source projects listed in [docs/sources.md](docs/sources.md). The harness is built on [Inspect AI](https://inspect.aisi.org.uk) from the UK AI Security Institute.
