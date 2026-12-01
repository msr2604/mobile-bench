# Mobile Bench

Benchmarks for AI on mobile engineering work: Android, iOS, Flutter and React Native.

[![CI](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml)
[![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)

> **Status: work in progress.** Review Bench is usable today with early results. Implementation Bench is planned.

General coding benchmarks say little about mobile work: lifecycle and process death, main-thread rules, offline data, platform permissions, accessibility and six UI frameworks with different failure modes. Mobile Bench measures AI tools on that work, with tasks taken from real open-source apps.

| Benchmark | Question it answers | Status |
| --- | --- | --- |
| [Review Bench](review-bench/) | Does an AI reviewer find real bugs in a mobile pull request, without raising false alarms on clean ones? | 0.6, 55 tasks, four models measured |
| Implementation Bench | Can an AI agent implement or fix a mobile feature so that it builds and its tests pass? | Planned |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="review-bench/docs/images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against clean-PR pass rate for four Claude models" src="review-bench/docs/images/tradeoff-light.svg" width="100%">
</picture>

*From Review Bench: the models that find the most bugs are not the ones that best leave clean pull requests alone. See the [full results](review-bench/README.md#results).*

## Layout

Each benchmark lives in its own folder with its own package, data, tests, documentation and changelog, and depends on nothing outside that folder. A benchmark can be used, versioned or moved to its own repository on its own.

```
mobile-bench/
├── review-bench/     Review Bench: package review_bench, command review-bench
└── impl-bench/       Implementation Bench (planned)
```

## Getting started

```bash
git clone https://github.com/msr2604/mobile-bench && cd mobile-bench/review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+
review-bench doctor && review-bench quickstart
```

See the [Review Bench README](review-bench/README.md) for everything else.

## Contributing

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). By taking part you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately as described in [SECURITY.md](SECURITY.md).

## License

Code is licensed under [Apache-2.0](LICENSE). Each benchmark's data has its own terms; for Review Bench see [review-bench/DATA_LICENSE.md](review-bench/DATA_LICENSE.md).
