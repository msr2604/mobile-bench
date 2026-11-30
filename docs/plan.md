# Plan

## Goal

An open benchmark that tells mobile teams how well AI reviewers catch real problems in Android and iOS PRs, for every major framework, and that AI tool makers can use to improve.

## v1 scope

- 6 frameworks: Compose, Android Views, SwiftUI, UIKit, Flutter, React Native.
- 8 buckets with ~55 tags underneath ([taxonomy](taxonomy.md)): correctness, lifecycle and concurrency, performance and resources, network/offline/data, compatibility, security and privacy, accessibility, localization.
- Leaderboard reports per bucket and per framework separately (not every combination: ~6 tasks per cell at 300 tasks). Grow toward ~400 if cells are too thin.
- ~50 tasks per framework (~300), ~60% mined, ~40% seeded, every answer backed by a fix commit or planted change, then an AI check and a blind self re-check after 7+ days.
- Text-only: the reviewer reads the diff. No build or device needed, so anyone can run it cheaply.

## Phases

| Phase | Work | Done when | Rough effort (part-time) |
| --- | --- | --- | --- |
| 0 | Scaffold: schema, scorer, miner, seeded samples (this repo) | CI green | Done |
| 0b | Modules with strict boundaries, packs for all six frameworks, learning loop, next-version planner, adoption tracking | Works end to end on a mock model; tests green | Done |
| 1 | Mine + seed 20 tasks per framework; labelling protocol tested | 120 accepted tasks | 3–4 weeks |
| 2 | Reach ~50 per framework; first baselines | 300 tasks; baseline table | 3–4 weeks |
| 3 | Baselines across tools (Claude Code, Codex, CodeRabbit-style prompt, open-source agent); per-framework and per-bucket results | Results write-up | 2 weeks |
| 4 | Public release: repo, Hugging Face dataset, leaderboard page, paper | Public | 2–3 weeks |
| 5 (v2) | Multi-file context: give the reviewer the repo, not only the diff; screenshot-based accessibility tasks | — | Later |

Total to public v1: about 10–14 weeks part-time.

## Metrics

- **Recall** (main score): share of labelled defects found at the right file and line (±2), whatever bucket the reviewer gives. Changed on 30 Nov 2026 after the first real runs: Sonnet and Opus found every mined bug at the right line but filed two under other reasonable buckets (a leak as memory rather than lifecycle).
- **Repeats**: every task is attempted 3 times by default (`--repeats`); scores are averaged, and the card lists recall per repeat and tasks whose outcome changes between attempts.
- **Clean pass rate** and **noise per clean task**: on PRs with no known defect, how often the reviewer stays quiet, and how many findings it raises.
- **Context mode** (`--context repo`): scores with repository access are reported apart from diff-only scores.
- **Bucket agreement**: share of found defects where the reviewer's bucket matches the key.
- **High-severity recall**: same, high-severity only.
- **False positives per PR**: noise. Reported next to recall, never hidden.
- Reported per framework, per bucket and per origin (mined vs seeded); tags used in the paper to explain misses.

## Risks

| Risk | Mitigation |
| --- | --- |
| Labels are subjective | Answer key from fix commits / planted changes only; AI check; blind self re-check after 7+ days; publish both agreement rates; public errata after release |
| Mined tasks are rare for some buckets (security_privacy, network_offline_data, compatibility) | Seed those buckets |
| Models have seen the code in training | Prefer recent commits; private held-out split |
| Licences (AGPL, MPL) | Keep excerpts small, keep licence + attribution per task, get a licensing check before release |
| Line-level scoring is too strict for some reviewers | Also report file-level recall |
