# Contributing to Review Bench

Thank you for your interest. Shared runs improve the leaderboard and the lessons for everyone, and real bugs from open-source mobile apps are the most useful contribution of all. This guide covers each way to help, from a two-minute share to new tasks and code.

By taking part you agree to follow the [Code of Conduct](../CODE_OF_CONDUCT.md). Report security problems privately as described in [SECURITY.md](../SECURITY.md).

## Ways to contribute

| Contribution | Effort | How |
| --- | --- | --- |
| Share your results and lessons | 2 minutes | `review-bench share --submit` |
| Try out proposed lessons | 1 command | `review-bench trial` |
| Judge alarms on clean tasks | 2 settings | `judge_model` and `auto_judge = true` under `[loop]` in `review-bench.toml` |
| Report a wrong answer key or an unfair task | An issue | Use the bug report template |
| Add tasks | 20–30 minutes per task | [Adding tasks](#adding-tasks) |
| Improve the code or docs | A pull request | [Development](#development) |

## Sharing results and lessons

```bash
review-bench share            # preview exactly what would be sent
review-bench share --submit   # open an issue on this repository with the GitHub CLI (gh)
```

Without the GitHub CLI, run `review-bench share --out bundle.json` and paste the file into a new "Share results and lessons" issue.

A bundle contains run summaries (scores and counts), generic lessons with their trial results, and judgments of alarms on clean tasks. A judgment names the benchmark task, the file and line inside that task's diff, the verdict and the judge's one-line note. A bundle never contains your code, prompts, keys, local paths or personal information; your GitHub account is the only identity.

Every Monday a GitHub Action merges shared bundles and opens a pull request:

- Full test-split runs of the current bench version, with at least three attempts per task, appear in [leaderboard/LEADERBOARD.md](leaderboard/LEADERBOARD.md).
- A reviewer lesson whose trials helped for at least two people, and hurt for nobody, is accepted for everyone and used by the `--lessons` variant in the next release. Authoring, scoring and tooling lessons go to a maintainer.
- An alarm on a clean task that at least two people's judges called real, more often than noise, is listed in `community/also_valid_candidates.md`. A maintainer adds it to a dev task's answer key; test keys change only with a new bench version.

The cross-user rules count GitHub accounts, so one person with two accounts could fake agreement. For that reason the intake opens a pull request instead of committing directly, and a maintainer reviews every lesson and candidate before it ships.

## Trying out lessons and judging alarms

```bash
review-bench lessons list     # shipped and local lessons
review-bench trial            # each proposed reviewer lesson on the dev split, without and with the lesson
```

A lesson that helps is kept on your machine immediately; share the trial so it counts for everyone. To judge alarms on clean tasks after every run, set `judge_model` and `auto_judge = true` under `[loop]` in `review-bench.toml`. To judge past runs, use `review-bench adjudicate logs/<file>.eval`; its judgments are included in your next share.

## Adding tasks

Follow [docs/task-collection.md](docs/task-collection.md). In short:

1. `review-bench mine work/<repo> --pack <pack>` lists likely fix commits; `review-bench mine-clean work/<repo> --pack <pack>` lists candidate clean pull requests.
2. Write a spec and run `review-bench build-task <spec>`. It builds the task and prints the code at every labelled line, so mistakes are easy to spot.
3. `review-bench ai-check --ids <id>` checks your answer key against the fix commit.
4. `review-bench notices` updates the third-party notices.
5. Open a pull request with the new lines in `packs/<pack>/tasks.jsonl`.

Rules: use only repositories whose licence allows redistributing short excerpts, record the licence in every task, use synthetic data in seeded tasks, and never include real personal data.

## Development

```bash
git clone https://github.com/msr2604/mobile-bench && cd mobile-bench/review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .

python -m unittest discover -s tests -t .   # standard library only, about a second
python -m review_bench validate             # every pack and task
```

Before opening a pull request:

- [ ] Tests and `review-bench validate` pass.
- [ ] New code stays inside its module's boundaries ([docs/architecture.md](docs/architecture.md)); `tests/test_architecture.py` enforces them.
- [ ] Docs and `CHANGELOG.md` are updated for user-visible changes.
- [ ] Changes to scoring, the reviewer prompt, task splits or test answer keys bump the bench version in `review_bench/core/__init__.py`, because scores from different versions are not comparable.

## For maintainers

The weekly intake (`.github/workflows/intake.yml` at the repository root) runs `review-bench intake --from-issues` every Monday. It merges shared bundles, applies the cross-user rules and opens a pull request; review it like any other contribution, then close the merged issues or rerun the intake with `--close`.

`review-bench plan` drafts the next version from coverage, runs, lessons and notes in `feedback/*.md` (git-ignored; remove personal details before saving notes there). Add `--model <model>` for an agent-written draft. Plans are saved to `runs/product/`; carry decisions over to the [roadmap](ROADMAP.md).

## License

Code contributions are licensed under [Apache-2.0](LICENSE). Task data and documentation contributions are licensed under CC BY 4.0, with excerpts of third-party code keeping their original licences ([DATA_LICENSE.md](DATA_LICENSE.md)).
