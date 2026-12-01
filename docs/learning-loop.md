# Learning loop

Every run can make the benchmark better, for the person who ran it and for everyone else, without letting the benchmark grade its own homework.

```
run ─► run card ─► lessons (automatic) ─► trial on the dev split ─► kept if it helps
   └─► judge alarms on clean tasks (automatic, if a judge model is set)
   └─► review-bench share ─► GitHub issue ─► weekly intake ─► pull request ─► next release
```

## After every run

`flows/loop.py` runs these steps automatically:

1. **Lessons.** `learn/observe.py` looks for patterns across all your run cards and writes or refreshes proposed lessons in `runs/lessons/`. Deterministic: the same cards always give the same lessons.
2. **Judgments.** If `[loop] judge_model` is set and `auto_judge = true`, a judge model decides whether each new alarm on a clean task is a real problem or noise. Results are kept in `runs/adjudication/judged.jsonl`.
3. **Sharing.** The run suggests `review-bench share`.

| Pattern | Scope | Meaning |
| --- | --- | --- |
| Replies that cannot be parsed | tooling | A formatting slip is counted as a miss |
| Findings just outside the line tolerance | scoring | Labels or tolerance may be too strict |
| Found at the right line, filed under another bucket | authoring | The boundary between two buckets is unclear |
| Defect missed by every model | authoring | The task may be unfair, or is genuinely hard |
| Many findings outside the key in one bucket (dev split) | reviewer | Reviewer noise, or real defects missing from the key |
| Low recall in one bucket (dev split) | reviewer | Reviewers overlook this kind of problem |

A pattern must repeat at least twice before it becomes a lesson.

## Trials

`review-bench trial` runs the dev split twice with the same model and number of repeats: once without and once with a proposed reviewer lesson.

| Outcome | Rule |
| --- | --- |
| Helps | Recall up by at least 2 points with no more than 0.05 extra false alarms per task, or false alarms down by at least 0.1 per task without losing recall |
| Hurts | Recall down by 2 points or more, or false alarms up by 0.1 per task or more |
| No effect | Anything else |

A lesson that helps is accepted on your machine. Share the trial so it counts for everyone.

## Across users

`review-bench share` sends a bundle as a GitHub issue. Every Monday a GitHub Action runs `review-bench intake`, which:

- adds full test-split runs to the [leaderboard](../leaderboard/LEADERBOARD.md);
- merges lessons, their reporters and their trials; a reviewer lesson that helped for at least two people and hurt for nobody is accepted for everyone;
- lists alarms on clean tasks that at least two people's judges called real in `community/also_valid_candidates.md`;
- opens a pull request for a maintainer to review.

## Safeguards

1. **Generic wording.** Lessons describe buckets and kinds of defects, never task ids, file paths, line numbers, repositories, links or model names. `core/lessonfile.py: lint()` rejects any that do, both when lessons are written and when bundles arrive.
2. **No tuning on the answers.** Reviewer lessons come only from dev-split evidence and change only the `--lessons` variant, which is reported separately from base scores.
3. **Keys change only by review.** Answer keys and scoring never change automatically: also_valid candidates and authoring, scoring and tooling lessons go to a maintainer.
4. **Shipped lessons stay intact.** Local learning writes to `runs/lessons/` and never edits or retires the lessons that ship with the project.
5. **Idempotent.** Counts come from all cards each time, so rerunning `learn` never inflates them.

## Commands

```bash
review-bench learn                 # refresh proposed lessons (also runs after every `run`)
review-bench lessons list          # shipped and local lessons with their status and trials
review-bench lessons accept <id>
review-bench lessons reject <id>
review-bench trial                 # try proposed reviewer lessons on the dev split
review-bench share                 # preview, then --submit, the bundle for the weekly intake
```
