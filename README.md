# Mobile Bench

Benchmarks for AI on mobile engineering work: Android, iOS, Flutter and React Native.

[![CI](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-bench/actions/workflows/ci.yml)
[![Code: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)

> **Status: work in progress.** Review Bench is usable today with early results; read its [limitations](review-bench/README.md#limitations) before relying on the ranking. Implementation Bench is a preview of the harness: it runs end to end on two demo tasks and has no tasks from real apps yet.

General coding benchmarks say little about mobile work: lifecycle and process death, main-thread rules, offline data, platform permissions, accessibility and six UI frameworks with different failure modes. Mobile Bench measures AI tools on that work, with tasks taken from real open-source apps.

| Benchmark | Question it answers | Status |
| --- | --- | --- |
| [Review Bench](review-bench/) | Does an AI reviewer find real bugs in a mobile pull request, without raising false alarms on clean ones? | 0.8, 116 tasks; six models measured |
| [Implementation Bench](impl-bench/) | Can an AI agent implement or fix a mobile feature so that it builds and its tests pass? | 0.1, harness preview; two demo tasks, no real-app tasks yet |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="review-bench/docs/images/tradeoff-dark.svg">
  <img alt="Scatter of bugs found against correct approvals for four Claude models, Gemini 4 Hydrogen and Gemini 4 Neon" src="review-bench/docs/images/tradeoff-light.svg" width="100%">
</picture>

*From Review Bench: the models that find the most bugs are not the ones that best leave clean pull requests alone. See the [full results](review-bench/README.md#results).*

## Layout

Each benchmark lives in its own folder with its own package, data, tests, documentation and changelog, and depends on nothing outside that folder. A benchmark can be used, versioned or moved to its own repository on its own.

```
mobile-bench/
├── review-bench/     Review Bench: package review_bench, command review-bench
└── impl-bench/       Implementation Bench: package impl_bench, command impl-bench
```

## Getting started

Install only the benchmark you want. Each one is its own Python package with its own command.

```bash
git clone https://github.com/msr2604/mobile-bench && cd mobile-bench
python3 -m venv .venv && source .venv/bin/activate        # Python 3.11+

pip install -e review-bench     # Review Bench: review-bench doctor && review-bench quickstart
pip install -e impl-bench       # Implementation Bench: impl-bench doctor && impl-bench demo
```

Both can be installed into the same environment. Each folder's README covers the rest: [Review Bench](review-bench/README.md), [Implementation Bench](impl-bench/README.md).

## Contributing

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). By taking part you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately as described in [SECURITY.md](SECURITY.md).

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

Code is licensed under [Apache-2.0](LICENSE). Each benchmark's data has its own terms; for Review Bench see [review-bench/DATA_LICENSE.md](review-bench/DATA_LICENSE.md).
