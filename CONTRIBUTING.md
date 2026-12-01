# Contributing

Every run of the bench can make it better for everyone. There are four ways to help, from easiest to most involved.

## 1. Share your results and lessons (2 minutes)

After you run the bench:

```bash
review-bench share            # preview exactly what would be sent
review-bench share --submit   # open an issue on this repo with the GitHub CLI (gh)
```

No `gh`? `review-bench share --out bundle.json`, then open a "Share results and lessons" issue and paste the file.

A bundle holds only: run summaries (scores and counts), generic lessons and their trial results, and judgments of alarms on clean tasks. Never code, prompts, keys, file paths or anything about you; your GitHub account is the only identity.

Each Monday a GitHub Action merges shared bundles and opens a pull request (`.github/workflows/intake.yml`):

- **Leaderboard**: your full, base runs appear in [leaderboard/LEADERBOARD.md](leaderboard/LEADERBOARD.md).
- **Lessons**: a reviewer lesson whose trials helped for at least two people, and hurt for nobody, is accepted for everyone and used by the `--lessons` variant in the next release. Authoring, scoring and tooling lessons go to a maintainer.
- **Judgments**: an alarm on a clean task that at least two people's judges called real is listed in `community/also_valid_candidates.md`; a maintainer adds it to the answer key.

Trust: the cross-user rules count GitHub accounts, so one person with two accounts could fake agreement. That is why the weekly intake opens a pull request instead of committing: a maintainer reviews every merged lesson and candidate before it ships.

## 2. Try out lessons (one command)

```bash
review-bench lessons list
review-bench trial            # tries every proposed reviewer lesson on the dev split: base vs with-lesson
```

A lesson that helps is kept on your machine right away; share the trial so it can count for everyone.

## 3. Judge alarms on clean tasks

Set a judge model in `review-bench.toml` (`[loop] judge_model`, `auto_judge = true`) and every run judges new alarms on clean PRs automatically. Or judge past runs with `review-bench adjudicate logs/<file>.eval`. Judgments are shared with `review-bench share`.

## 4. Add tasks

Real bugs from open-source mobile apps are the most valuable contribution. See [docs/task-collection.md](docs/task-collection.md):

1. `review-bench mine work/<repo> --pack <pack>` lists likely fix commits; `review-bench mine-clean` lists clean PRs.
2. Write a spec and `review-bench build-task <spec>`: it builds the task and prints the code at every labelled line.
3. `review-bench ai-check --ids <id>` checks your key against the fix commit.
4. Open a pull request with the task line added to `packs/<pack>/tasks.jsonl`.

Rules: code from repos whose licence allows it, licence recorded per task, synthetic data only in seeded tasks, never real personal data.

## Code

```bash
python -m unittest discover -s tests -t .   # standard library only
python -m review_bench validate
```

Modules have strict boundaries ([docs/architecture.md](docs/architecture.md)); `tests/test_architecture.py` fails if a module imports something outside its row.
