# Review Bench

Can an AI reviewer find the real bug in a mobile pull request, and stay quiet when there is none?

[![CI](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml)
[![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)
[![Labels: CC BY 4.0](https://img.shields.io/badge/labels-CC%20BY%204.0-lightgrey)](DATA_LICENSE.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

> **Status: work in progress.** Labels are checked by models and against later commits, and six models have been measured on bench 0.8 so far: four Claude models, Gemini 4 Hydrogen and Gemini 4 Neon. More models are coming soon.

Review Bench gives an AI reviewer real pull requests from open-source Android, iOS, Flutter and React Native apps. Some introduced a bug that was fixed later; some are clean. It scores whether the reviewer points to the bug at the right file and line, and whether it leaves clean pull requests alone.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/example-dark.svg">
  <img alt="A real bug from DuckDuckGo Android that lived about seven years: the reviewer flags the line that loads an untrusted fallback URL" src="docs/images/example-light.svg" width="100%">
</picture>

*An example task. This bug shipped in DuckDuckGo's Android browser and stayed for about seven years; the reviewer found it from the pull request alone.*

## How it works

```mermaid
flowchart LR
    PR["Pull request<br/>title, description, diff"] --> R["AI reviewer"]
    R --> F["Up to 5 findings<br/>file, line, reason"]
    F --> M{"Match against the<br/>answer key"}
    K["Answer key<br/>from the real fix commit"] --> M
    M --> B["Bugs found"]
    M --> C["Correct approvals"]
    B --> S["Review score"]
    C --> S
```

- **116 tasks** across Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native: 54 real bugs and 46 clean pull requests from 13 open-source apps, plus 16 seeded bugs. 12 of the clean pull requests contain a decoy: code that looks wrong at a glance but is correct.
- **Two diff sizes.** By default the reviewer sees the PR trimmed to the code around each bug. `--context full` shows the whole PR instead, so the bug is buried among every other change.
- **A bug counts as found** when one of the first five findings names the right file within two lines. Any other finding is a false alarm, unless it matches a smaller problem the answer key already accepts as real.
- **The review score** is the harmonic mean of bugs found and correct approvals, so a reviewer has to do both to score well.

Details: [how it works](docs/how-it-works.md) and [how tasks are labelled](docs/task-collection.md).

## Results

Bench 0.8, test split: 81 tasks (40 bugs in 37 tasks and 44 clean pull requests), three attempts each. Every model ran at its High setting (high effort for Claude). Brackets give a 95% range. **Correct approvals** is the share of clean pull requests where the reviewer raised no false alarm, as a good human reviewer would approve them. **Time per review** is the median seconds one review took through the route used (Claude Code CLI or Antigravity CLI), so it reflects the route and its servers as well as the model.

**Trimmed diff** (default):

| Model | Review score | Bugs found | Correct approvals | False alarms per task | Time per review |
| --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | **75%** (65–84) | 87% | 67% | 0.95 | 31 s |
| Claude Sonnet 5.5 | **75%** (65–84) | 94% | 62% | 1.06 | 14 s |
| Gemini 4 Neon | 67% (55–78) | 95% | 52% | 1.31 | 110 s |
| Claude Opus 5.5 | 60% (47–71) | 92% | 45% | 1.55 | 14 s |
| Claude Fable 5.2 | 51% (37–65) | 92% | 36% | 1.47 | 30 s |
| Claude Haiku 5.5 | 21% (11–31) | 79% | 12% | 1.98 | 22 s |

**Full diff** (`--context full`):

| Model | Review score | Bugs found | Correct approvals | False alarms per task | Time per review |
| --- | --- | --- | --- | --- | --- |
| Gemini 4 Hydrogen | **76%** (66–84) | 87% | 67% | 0.96 | 37 s |
| Claude Sonnet 5.5 | 71% (61–80) | 88% | 60% | 1.05 | 16 s |
| Gemini 4 Neon | 67% (54–78) | 91% | 53% | 1.28 | 119 s |
| Claude Opus 5.5 | 57% (45–68) | 82% | 44% | 1.44 | 16 s |
| Claude Fable 5.2 | 45% (31–58) | 91% | 30% | 1.42 | 34 s |
| Claude Haiku 5.5 | 29% (17–40) | 74% | 18% | 1.86 | 26 s |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against correct approvals for four Claude models, Gemini 4 Hydrogen and Gemini 4 Neon, trimmed diff" src="docs/images/tradeoff-light.svg" width="100%">
</picture>

Finding bugs is the easy part: Gemini 4 Neon, Sonnet, Opus and Fable find more than nine in ten. What separates the models is false alarms. Gemini 4 Hydrogen and Sonnet share the top score by different routes: Hydrogen raises the fewest false alarms and passes 67% of the clean pull requests but finds 87% of the bugs, while Sonnet finds 94% and passes 62%. Their ranges overlap almost entirely, so neither is ahead. Gemini 4 Neon finds the most bugs (95%) but passes only 52%, which puts it third. Opus passes 45% and Fable 36%. With the whole pull request in view, Opus finds 10 points fewer bugs and Sonnet 7; no model's review score changes by more than chance could explain. On bench 0.7, the Claude Code CLI's default effort changed the Claude scores by only a few points ([details](docs/results.md#effort)), and letting the reviewer read the whole repository barely changed them.

**The ranking depends on how small comments are counted.** One low-severity comment is enough to fail a clean pull request. If low-severity findings are ignored, Sonnet scores 85%, Opus 78%, Hydrogen 76%, Neon and Fable 74%, and Haiku 41% on the trimmed diff, so treat the review score as a measure of restraint as much as of skill ([details](docs/results.md#severity)).

[Full results](docs/results.md): ranges for every number, [the data behind them](docs/results.md#check-the-numbers), repository mode, and results by framework and kind of bug. [Leaderboard](leaderboard/LEADERBOARD.md): self-reported runs shared with `review-bench share` (so far only the maintainer's own).

## Quickstart

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/quickstart-dark.svg">
  <img alt="A terminal running review-bench quickstart: eight tasks with Claude Sonnet, then a review score of 62%" src="docs/images/quickstart-light.svg" width="100%">
</picture>

```bash
git clone https://github.com/msr2604/mobile-bench && cd mobile-bench/review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+

review-bench doctor       # checks your setup
review-bench init         # picks your model
review-bench quickstart   # one real bug per framework plus clean PRs, about a minute
review-bench report       # what it caught, what it missed, how noisy it was
```

It runs on any provider [Inspect AI](https://inspect.aisi.org.uk) supports (OpenAI, Google, Anthropic, OpenRouter and others), or on `claudecode/<model>` with your Claude login and `antigravity/<model>` (Gemini) with your Google AI plan. For the full test split, `review-bench run --split test`; for every option, see [running the benchmark](docs/how-it-works.md#running-the-benchmark).

## Limitations

- **Small, and partly too easy.** Every model finds the bugs in about 60% of the bug tasks on every attempt, so the rest decide the differences. 40 test bugs and 44 clean pull requests give wide ranges, and the gaps between neighbouring models are often within them; per-framework numbers are only indicative. Most test bugs (24 of 40) are correctness bugs, and many of those are general logic errors rather than mobile-specific ones. The default test split has no accessibility, compatibility or localization bugs.
- **One person, model-checked labels.** One person mined and labelled the tasks, working with AI assistants (Claude). Every bug's answer key traces to a fix commit. A clean pull request has no such proof: it is clean because no later fix touched it and two model checks found nothing. No second person has reviewed the labels.
- **Some clean labels are wrong.** In December 2026 a model audited 22 of the 44 clean test pull requests, including the 14 that no model passes reliably. It judged two to contain a real bug (`swiftui-icecubes-clean-lists-widget` and `flutter-ente-clean-auth-theme-persist`; later commits in both apps support this) and 11 to contain a smaller real problem the key does not accept. These are model judgements, backed by the later commits. Keys are frozen within a version, so the published scores still include all of them; they will be corrected in the next version. Leaving out the two moves each score by one or two points.
- **The checkers are also ranked.** Claude Opus and Gemini 4 Hydrogen checked the labels and are among the models scored, which may favour them. Hydrogen found nothing to block on the clean pull requests it checked, and it also ranks first on correct approvals.
- **The test split shaped the rules.** Scoring rules and accepted extra findings (`also_valid`) were adjusted after looking at runs on the test split, so scores are likely higher than on truly unseen tasks.
- **The wording gives a clue.** Clean pull requests were picked by skipping commits whose subject says "fix", "bug", "crash" or similar; bug pull requests were not. So 12 of the 37 bug pull requests in the results use such a word in their title or description, against 3 of the 44 clean ones. A reviewer could guess from that without reading the code. Whether any model does has not been tested.
- **Location, not reasoning.** A finding counts by file and line; its explanation is not judged. In a sample of 72 credited findings, 66 (92%) described the same bug as the key, as judged by a model. Five randomly chosen added lines find 34% of the bugs in diff mode (22% with full diffs). A simple script with no model does better: picking five evenly spaced added lines that look like program logic finds 57% (38% with full diffs). Read "bugs found" against that floor.
- **Different routes.** Claude ran through the Claude Code CLI and Gemini through the Antigravity CLI, which needs one extra instruction line. Some of the gap between the two families may come from the route, not the model.
- **Public code and keys.** Models may have seen these apps, or their fixes, in training, and the answer keys are in this repository. There is no private held-out split yet.

## Documentation

| Topic | Page |
| --- | --- |
| Full results | [docs/results.md](docs/results.md) |
| Scoring, buckets and run options | [docs/how-it-works.md](docs/how-it-works.md) |
| How tasks are found and labelled | [docs/task-collection.md](docs/task-collection.md) |
| Buckets and tags | [docs/taxonomy.md](docs/taxonomy.md) |
| How the benchmark learns from use | [docs/learning-loop.md](docs/learning-loop.md) |
| Code layout and extending it | [docs/architecture.md](docs/architecture.md) |
| Source apps · related work · plans | [sources](docs/sources.md) · [related work](docs/related-work.md) · [roadmap](ROADMAP.md) |

## Contributing

Sharing a run takes two minutes (`review-bench share --submit`). New tasks from real bugs help most. See [CONTRIBUTING.md](CONTRIBUTING.md).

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

Code: [Apache-2.0](LICENSE). Tasks, labels and docs: CC BY 4.0. Code excerpts inside mined tasks keep their apps' licences (Apache-2.0, MIT, MPL-2.0, AGPL-3.0); see [DATA_LICENSE.md](DATA_LICENSE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Use `--exclude-licenses AGPL-3.0,MPL-2.0` for permissively licensed tasks only. Mined tasks build on the apps listed in [sources](docs/sources.md); the harness is built on [Inspect AI](https://inspect.aisi.org.uk) from the UK AI Security Institute.
