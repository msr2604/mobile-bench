# Architecture

Small modules with strict boundaries. Each one has its own input and output, talks to the others only through files, and can be moved to its own repo by copying its folder plus `core`.

```
                 packs/<framework>/  (data: pack.json + tasks.jsonl)
                          |
   mine --> new tasks --> |
                          v
 core (contracts) <--- runner --> runs/*.json (run cards) --> learn --> lessons/*.md
                                          |                               |
                                          +----------> product <----------+
                                                          ^
                          maintainer --> snapshots/*.json-+   (optional, owner only)
```

## Modules

| Module | Input | Output | May import |
| --- | --- | --- | --- |
| `core` | packs, tasks, lesson files, run cards | the shared contracts | nothing internal; standard library only |
| `runner` | packs + a model | run cards (`runs/`); repo snapshots for `--context repo` (`work/.snapshots/`) | `core`, `inspect_ai` |
| `label` | tasks + fix commits in `work/` | `labels.ai_check` in each task | `core` (`inspect_ai` for the model call) |
| `mine` | a cloned app repo + a pack | candidate fix commits | `core` |
| `learn` | run cards | lesson files (`lessons/`) | `core` (`inspect_ai` only for optional rewording) |
| `product` | run cards, lessons, packs, `feedback/`, snapshots | a plan draft (`runs/product/`) | `core` (`inspect_ai` only for the optional agent) |
| `maintainer` | GitHub, PyPI, Hugging Face, Semantic Scholar | snapshots and an impact report in `MAINTAINER_HOME` | nothing internal |
| `usage` | a finished command | one OpenTelemetry log event, only with consent | nothing internal |
| `report` | a run card (+ leaderboard) | a Markdown report | `core` |
| `community` | runs, lessons, judgments; shared bundles | bundles, merged lessons, `leaderboard/`, `community/` | `core` |
| `flows` | settings + the modules above | onboarding, after-run loop, lesson trials | any module (the only orchestration layer) |
| `relay/` (not Python) | usage events | cleaned events to the OTLP backend | its own folder; deploys alone |

`review_bench/cli.py` is the only file that imports more than one module. `tests/test_architecture.py` fails the build if a module imports something outside its row, if a new module is not listed, or if a pack contains code.

## File contracts

- **Pack** (`packs/<id>/pack.json`): `id`, `name`, `platforms`, `languages`, `file_globs`, `reviewer_context`, `miner_signals` (bucket -> search strings). Checked by `core/packs.py`.
- **Task** (`packs/<id>/tasks.jsonl`): see [schema/task.schema.json](../schema/task.schema.json). Checked by `core/tasks.py`.
- **Run card** (`runs/<run_id>.json`, schema `review-bench/run-card@1`): model, variant, selection, totals, per pack / split / bucket, and one row per task with found, missed, false positives and near misses. Scores and counts only: no reviewer text, no task content, so cards are safe to share. Built by `core/runcard.py`.
- **Lesson** (`lessons/<status>/<id>.md`): JSON front matter (`scope`, `status`, `seen`, `source_splits`, `evidence`) plus Lesson / Why / How to apply. Read and written by `core/lessonfile.py`.
- **Snapshot** (`MAINTAINER_HOME/snapshots/<date>.json`): raw source data plus a flat `summary`.

## Locations

All data folders move with environment variables: `REVIEW_BENCH_PACKS`, `REVIEW_BENCH_RUNS`, `REVIEW_BENCH_LESSONS`, `REVIEW_BENCH_FEEDBACK`, `MAINTAINER_HOME`.

## Adding things

- **A framework:** add `packs/<id>/` with `pack.json` and `tasks.jsonl`. No code.
- **A bucket or tag:** edit `core/taxonomy.py`, then regenerate `docs/taxonomy.md`.
- **A module:** add `review_bench/<name>/`, one row in `ALLOWED` in `tests/test_architecture.py`, and a command in `cli.py`.
