# Learning loop

Each run can improve the benchmark for the person who ran it and, once shared, for everyone else. The loop is designed so that the benchmark never grades its own homework: answer keys and scoring change only through a maintainer's pull request.

```
run ─► run card ─► lessons (automatic) ─► trial on the dev split ─► kept if it helps
   └─► judge alarms on clean tasks (automatic, if configured)
   └─► review-bench share ─► GitHub issue ─► weekly intake ─► pull request ─► next release
```

## After every run

`flows/loop.py` runs three steps after each run.

First, `learn/observe.py` looks for patterns across all of your run cards and writes or refreshes proposed lessons in `runs/lessons/`. The same cards always produce the same lessons. A pattern must appear at least twice before it becomes a lesson.

| Pattern | Scope | What it suggests |
| --- | --- | --- |
| Replies that cannot be parsed | tooling | A formatting slip is being counted as a miss |
| Findings just outside the line tolerance | scoring | Labels or tolerance may be too strict |
| Found at the right line but filed under another bucket | authoring | The boundary between two buckets is unclear |
| A bug that every model missed | authoring | The task may be unfair, or is genuinely hard |
| Many findings outside the key in one bucket (dev split) | reviewer | Reviewer noise, or real problems missing from the key |
| Low recall in one bucket (dev split) | reviewer | Reviewers overlook this kind of problem |

Second, if both `judge_model` and `auto_judge = true` are set under `[loop]` in `review-bench.toml`, a judge model decides whether each new alarm on a clean task is a real problem or noise. Judgments are stored in `runs/adjudication/judged.jsonl`. `review-bench adjudicate <logs>` judges past runs and writes to the same file.

Third, the run suggests `review-bench share`.

## Trials

`review-bench trial` runs the dev split once without lessons, then once for each proposed reviewer lesson with only that lesson added, using the same model and number of repeats. The run without lessons is shared by all trials.

| Outcome | Rule |
| --- | --- |
| Helps | Bugs found up by at least 2 points with at most 0.05 more false alarms per task, or false alarms down by at least 0.1 per task with no loss in bugs found |
| Hurts | Bugs found down by 2 points or more, or false alarms up by 0.1 per task or more |
| No effect | Anything else |

A lesson that helps is accepted on your machine. Share the trial so it counts for everyone.

## Across users

`review-bench share` sends a bundle as a GitHub issue. The bundle holds run summaries, generic lessons with their trial results, and judgments of alarms on clean tasks (task id, file, line, verdict and the judge's one-line note). It holds no code, prompts or keys.

Every Monday a GitHub Action runs `review-bench intake`, which:

- adds eligible test-split runs to the [leaderboard](../leaderboard/LEADERBOARD.md), counting each person's latest run per model;
- merges lessons, reporters and trials, and accepts a reviewer lesson for everyone once it helped for at least two people and hurt for nobody;
- lists alarms on clean tasks that at least two people's judges called real, and more often real than noise, in `community/also_valid_candidates.md`;
- opens a pull request for a maintainer to review.

A maintainer adds accepted candidates to dev tasks directly. Candidates on test tasks wait for the next bench version, because test keys are frozen within a version.

## Safeguards

- Lessons describe buckets and kinds of defects, never task ids, file paths, code identifiers, line numbers, repositories, links or model names. `lint()` in `core/lessonfile.py` rejects any that do, both when lessons are written and when bundles arrive. Each text field must be a single line and not a heading, so a shared lesson cannot hide a second one.
- Reviewer lessons come only from dev-split evidence and change only the `--lessons` variant, which is reported separately from base scores.
- Answer keys and scoring never change automatically. `also_valid` candidates and authoring, scoring and tooling lessons go to a maintainer.
- Local learning writes to `runs/lessons/` and never edits or retires the lessons that ship with the project. Lessons that have trial results are never retired automatically.
- Counts are recomputed from all cards each time, so running `learn` again never inflates them.
- The cross-user rules count GitHub accounts, so one person with two accounts could fake agreement. This is why the intake opens a pull request instead of committing directly.

## Commands

```bash
review-bench learn                 # refresh proposed lessons (also runs after every `run`)
review-bench lessons list          # shipped and local lessons with their status and trials
review-bench lessons accept <id>
review-bench lessons reject <id>
review-bench trial                 # try proposed reviewer lessons on the dev split
review-bench adjudicate <logs>     # judge alarms on clean tasks in past runs
review-bench share                 # preview the bundle; add --submit to send it
```
