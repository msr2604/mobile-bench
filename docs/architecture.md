# Architecture

The code is a set of small modules with strict boundaries. Each module has one job, reads and writes well-defined files, and imports only `core`. One orchestration layer (`flows`) and the command line (`cli.py`) combine them. Any module can be copied out with `core` and used on its own.

```
packs/<pack>/  ──►  runner  ──►  runs/*.json (run cards)  ──►  learn  ──►  lessons
   ▲                                   │                                      │
   │                                   ├──►  report   (readable summary)      │
  mine (new tasks)                     ├──►  label    (judge clean alarms)    │
  label (AI check of keys)             └──►  community ◄───────────────────────┘
                                              │  share bundles, weekly intake, leaderboard
                                              ▼
                                         product (next-version plan)
```

## Modules

| Module | Reads | Writes | May import |
| --- | --- | --- | --- |
| `core` | packs, tasks, run cards, lesson files, settings | the shared formats and rules | standard library only |
| `runner` | packs and a model | run cards in `runs/`; repository snapshots for `--context repo` in `~/.cache/review-bench/snapshots/` (or `$REVIEW_BENCH_SNAPSHOTS`) | `core`, Inspect AI |
| `mine` | a cloned app repository and a pack | candidate fix commits, candidate clean PRs, built tasks | `core` |
| `label` | tasks, fix commits in `work/`, Inspect logs | `labels.ai_check` in each task; judgments of clean-task alarms | `core`, Inspect AI |
| `learn` | run cards | local lessons in `runs/lessons/` | `core` |
| `report` | a run card and the leaderboard | a Markdown report | `core` |
| `product` | run cards, lessons, packs, `feedback/` | a plan draft in `runs/product/` | `core`, Inspect AI (optional agent) |
| `community` | local runs, lessons and judgments; shared bundles | bundles, merged lessons, `leaderboard/`, `community/` | `core` |
| `flows` | settings and the modules above | onboarding, the after-run loop, lesson trials | any module |

`tests/test_architecture.py` enforces the "May import" column: the build fails if a module imports outside its row, if a new module is not listed, or if a pack contains code.

## File formats

| Format | Where | Defined in |
| --- | --- | --- |
| Pack | `packs/<id>/pack.json`: `id`, `name`, `platforms`, `languages`, `file_globs`, `reviewer_context`, `miner_signals` | `core/packs.py` |
| Task | `packs/<id>/tasks.jsonl`, one task per line | [schema/task.schema.json](../schema/task.schema.json), `core/tasks.py` |
| Run card | `runs/<run_id>.json` (`review-bench/run-card@1`): model, selection, totals, per pack, split and bucket, stability, one row per attempt. Scores and counts only, never reviewer text | `core/runcard.py` |
| Lesson | `<lessons dir>/<status>/<id>.md`: JSON front matter (`scope`, `status`, `seen`, `source_splits`, `trials`, `reporters`) and Lesson / Why / How to apply | `core/lessonfile.py` |
| Bundle | what `review-bench share` sends (`review-bench/bundle@1`): run summaries, lessons, trials, judgments | `community/bundle.py` |
| Settings | `review-bench.toml` (project) and `~/.config/review-bench/config.toml` (user) | `core/config.py` |

## Shipped and local lessons

`lessons/` ships with the project and changes only through the maintainers' intake. Lessons learned from your own runs live in `runs/lessons/`, which git ignores. When both hold the same lesson, a decision made upstream (accepted or rejected) wins; otherwise your local copy wins and keeps both sets of trials.

## Locations

Each data folder can be moved with an environment variable:

| Variable | Default |
| --- | --- |
| `REVIEW_BENCH_PACKS` | `packs/` |
| `REVIEW_BENCH_RUNS` | `runs/` |
| `REVIEW_BENCH_LESSONS` | `lessons/` (shipped) |
| `REVIEW_BENCH_LOCAL_LESSONS` | `runs/lessons/` |
| `REVIEW_BENCH_WORK` | `work/` (source repository clones) |
| `REVIEW_BENCH_COMMUNITY` | `community/` |
| `REVIEW_BENCH_LEADERBOARD` | `leaderboard/` |
| `REVIEW_BENCH_FEEDBACK` | `feedback/` |
| `REVIEW_BENCH_SNAPSHOTS` | `~/.cache/review-bench/snapshots/` (repository snapshots for `--context repo`) |
| `CLAUDE_BIN` | `claude` on your `PATH` (the Claude Code CLI used by `claudecode/` models) |

## Extending

- A framework: add `packs/<id>/` with `pack.json` and `tasks.jsonl`. No code changes.
- A bucket or tag: edit `core/taxonomy.py` and [taxonomy.md](taxonomy.md).
- A module: add `review_bench/<name>/`, a row in `ALLOWED` in `tests/test_architecture.py`, and a command in `cli.py`.
