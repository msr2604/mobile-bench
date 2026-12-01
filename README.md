# Mobile Review Bench

**A benchmark for AI code review of mobile pull requests: Android, iOS, Flutter and React Native.**

[![CI](https://github.com/msr2604/mobile-review-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-review-bench/actions/workflows/ci.yml)
[![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey)](DATA_LICENSE.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

Mobile Review Bench measures two things about an AI code reviewer: whether it finds real bugs in mobile pull requests at the right file and line, and whether it stays quiet when there is nothing to find. Tasks come from real fixes in open-source apps such as Wikipedia, Firefox, Thunderbird, DuckDuckGo, Bluesky and Immich, and every mined answer points to the commit that proves it.

## Highlights

- **Real bugs with traceable answers.** 58 tasks, 27 of them mined from 11 open-source apps. Each mined answer key comes from the commit that fixed the bug.
- **Every major framework, scored separately.** Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native.
- **False alarms count.** Clean pull requests with no known defect measure how often a reviewer raises noise, the most common complaint about AI reviewers.
- **Beyond the diff.** In `--context repo` mode the reviewer can read the repository at the pull request's commit, for bugs that only make sense with the surrounding code.
- **Comparable results.** Three attempts per task by default, stability reported per task, a versioned scoring method and a private held-out split.
- **Any model.** Built on [Inspect AI](https://inspect.aisi.org.uk): OpenAI, Google, Anthropic, OpenRouter and more. Claude Code users can use their Claude login with `claudecode/<model>`.
- **Improves with use.** Runs propose lessons, lessons are tried out before they are kept, and a weekly intake merges what every user shares.

## Quickstart

```bash
git clone https://github.com/msr2604/mobile-review-bench && cd mobile-review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+

review-bench doctor       # checks your setup and explains how to fix what is missing
review-bench init         # chooses your model; writes review-bench.toml
review-bench quickstart   # one real bug per framework plus two clean PRs, in about a minute
review-bench report       # what your reviewer caught, what it missed, and how noisy it was
```

Then run the full test split and share the result:

```bash
review-bench run --split test     # 29 tasks, 3 attempts each
review-bench share --submit       # adds your run to the leaderboard
```

## Results

Preliminary results on bench 0.5, test split (29 diff-mode tasks: 19 real bugs and 10 clean pull requests), three attempts per task. Labels are still being re-checked, so treat these as early numbers.

| Model | Bugs found | Serious bugs found | Stays quiet on clean PRs | False alarms per task | Bucket agreement |
| --- | --- | --- | --- | --- | --- |
| Claude Opus 5.5 | 95% | 100% | 63% | 1.37 | 79% |
| Claude Sonnet 5.5 | 92% | 92% | 80% | 1.17 | 82% |
| Claude Fable 5.2 | 90% | 96% | 77% | 1.32 | 72% |
| Claude Haiku 5.5 | 83% | 75% | 10% | 2.40 | 64% |

All four models were run through the Claude Code CLI (`claudecode/<model>`). Results for other providers are welcome: see [Contributing](#contributing).

Bugs found: share of labelled defects with a finding at the right file and line (±2). Stays quiet: share of clean pull requests with no finding outside the accepted list. See the [leaderboard](leaderboard/LEADERBOARD.md) for shared runs.

## How it works

The reviewer receives a pull request (title, description and a diff with new-file line numbers) and returns findings as JSON: file, line, category, severity and a one-sentence reason. Findings are matched to the answer key.

| Task type | What it is | Scored on |
| --- | --- | --- |
| Defect | A pull request that introduced a real bug (mined) or a planted one (seeded) | Bugs found |
| Clean | A merged pull request with no known defect | Staying quiet |
| Context | A real bug that needs other files of the repository to recognise | Bugs found, in `--context repo` runs |

Every defect has one of eight **buckets**, refined by tags that map to Android vitals, OWASP MASVS and WCAG 2.2 ([taxonomy](docs/taxonomy.md)):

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

A finding counts as a catch at the right file and line whatever bucket the reviewer chooses; bucket agreement is reported separately. Style, naming and architecture opinions are not scored and count as false alarms.

## Running the benchmark

```bash
review-bench run --split test                         # all frameworks
review-bench run --split test --packs compose,swiftui # selected frameworks
review-bench run --split test --platform ios          # SwiftUI, UIKit, Flutter and React Native on iOS
review-bench run --split test --context repo          # the reviewer may read the repository (claudecode/ models)
review-bench run --split test --exclude-licenses AGPL-3.0
review-bench run --model openrouter/<provider>/<model> --split test
```

Each run writes a run card to `runs/` (scores and counts only) and refreshes proposed lessons. You can also use Inspect directly: `inspect eval review_bench/runner/inspect_task.py -T split=test --model <model>`, then `review-bench card <log>`.

## Documentation

| Topic | Page |
| --- | --- |
| How tasks are found, built and labelled | [docs/task-collection.md](docs/task-collection.md) |
| Buckets, tags and why they were chosen | [docs/taxonomy.md](docs/taxonomy.md) |
| How the benchmark learns from use | [docs/learning-loop.md](docs/learning-loop.md) |
| Modules, file formats and extending the code | [docs/architecture.md](docs/architecture.md) |
| Source projects | [docs/sources.md](docs/sources.md) |
| Related benchmarks and tools | [docs/related-work.md](docs/related-work.md) |
| Planning and the weekly intake | [docs/maintaining.md](docs/maintaining.md) |
| What is next | [ROADMAP.md](ROADMAP.md) |

## Contributing

Sharing a run takes two minutes, and new tasks from real bugs are the most valuable contribution. See [CONTRIBUTING.md](CONTRIBUTING.md).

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

Code is licensed under [Apache-2.0](LICENSE). Our data (seeded tasks, answer keys, labels, lessons and documentation) is licensed under CC BY 4.0. Excerpts of open-source apps inside mined tasks keep their original licences; see [DATA_LICENSE.md](DATA_LICENSE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). To use only permissively licensed tasks, add `--exclude-licenses AGPL-3.0`.

## Acknowledgements

Mined tasks build on the work of the open-source projects listed in [docs/sources.md](docs/sources.md). The harness is built on [Inspect AI](https://inspect.aisi.org.uk) from the UK AI Security Institute.
