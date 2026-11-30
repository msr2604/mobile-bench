# Learning loop

Every run makes the bench a little better, without letting it grade its own homework.

```
run -> run card -> observe (all cards) -> proposed lessons -> maintainer accepts / rejects
                                                              |
                     accepted reviewer tips (dev only) -> --lessons variant
                     accepted authoring / scoring / tooling -> how tasks, scoring and the harness change
```

## What it looks for

Found by `learn/observe.py` across all run cards. Deterministic: the same cards always give the same lessons.

| Pattern | Scope | Meaning |
| --- | --- | --- |
| Replies that cannot be parsed | tooling | A formatting slip is being counted as a miss |
| Line just outside tolerance | scoring | Labels or tolerance may be too strict for this bucket |
| Found at the right line, filed under another bucket | authoring | The boundary between two buckets is unclear (lowers bucket agreement, not recall) |
| Defect missed by every model | authoring | The task may be unfair, or is genuinely hard |
| Many findings outside the key in one bucket (dev) | reviewer | Reviewer noise, or real defects missing from the key |
| Low recall in one bucket (dev) | reviewer | Reviewers skip this kind of problem |

A pattern must repeat (at least twice) before it becomes a lesson.

## Rules that keep it honest

1. **Generic wording.** Lessons name buckets and kinds of defects, never task ids, file paths, line numbers, repos, links or model names. `learn/lessons.py: lint()` rejects any that do. Specifics live only in the `evidence` field.
2. **A person decides.** New lessons are `proposed`. Only `accepted` lessons change anything. Rejected lessons stay rejected even when the pattern repeats.
3. **No tuning on the answers.** Reviewer tips may only come from dev-split evidence, and they are used only in the `--lessons` ("learned") variant, which is reported separately from the base score.
4. **Idempotent.** Counts come from all cards each time, so re-running `learn` never inflates them.

## Commands

```bash
review-bench learn                      # refresh proposed lessons from all run cards (runs after every `run`)
review-bench learn --polish <model>     # optional: reword proposed lessons; must still pass the lint
review-bench lessons list
review-bench lessons accept <id>
review-bench lessons reject <id>
review-bench lessons export --out lessons-to-share.md   # without evidence, ready for an issue or PR upstream
```
