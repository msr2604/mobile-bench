# Collecting and labelling tasks

This guide explains how tasks are found, built and labelled. Contributions follow the same process; see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Task types

| Type | What it is | How it is scored |
| --- | --- | --- |
| **Mined defect** | A real pull request that introduced a bug, paired with the later commit that fixed it | Recall: a finding at the right file and line |
| **Seeded defect** | A synthetic snippet with exactly one planted problem; fills buckets that are rare in history | Recall |
| **Clean** | A merged pull request with no known defect | Stays quiet: no finding outside `also_valid` |
| **Context** | A mined defect whose buggy line is in the diff but needs 1–3 other files to recognise | Recall, in `--context repo` runs only |

Target mix per framework: about 60% mined and 40% seeded defects, plus clean tasks.

## Finding mined defects

1. Clone a source repository into `work/` (git-ignored), ideally with `git clone --filter=blob:none`. See [sources.md](sources.md).
2. `review-bench mine work/<repo> --pack <pack> --since <date>` lists likely fix commits. The search strings live in `packs/<pack>/pack.json` (`miner_signals`).
3. For each candidate fix, find the commit that introduced the problem: `git log -S '<buggy line>' -- <path>`, `git blame` or `git log -L`.
4. Keep the task only if:
   - it is a real bug, not a style change or a product decision;
   - a careful reviewer could see it from the introducing diff alone (or, for context tasks, from the diff plus 1–3 named files);
   - the introducing commit is a normal change, not a mass refactor, move, rename or language conversion;
   - the trimmed diff is under about 400 lines.
5. Write a spec and run `review-bench build-task <spec> --check`. It builds the task, validates it and prints the code at every labelled line. Run it again without `--check` to add the task to its pack. The spec format is documented at the top of `review_bench/mine/build.py`.

Prefer fixes made after the training cutoff of the models under test, so the answer is unlikely to be in their training data.

## Finding clean tasks

`review-bench mine-clean work/<repo> --pack <pack>` lists merged commits at least six months old whose files no later fix, bug, crash or revert commit touched. Read each one in full and drop it if you see a real problem: in practice many candidates have one. Build clean tasks with `"clean": true` and `"defects": []`, and list minor real issues as `also_valid` so reviewers who mention them are not counted as noisy.

## Labelling protocol

One person labels each task. Trust comes from evidence rather than from a second rater: the answer key is what the code history proves, and every label is checked twice more before it counts.

1. **Answer from evidence.** For mined tasks, the defect is what the fix commit changed. For seeded tasks, it is the planted change. Never add a defect from opinion. Record the evidence in `labels.evidence`, for example "fix_commit abc123 adds contentDescription at line 76".
2. **Label.** Set the bucket (`category`), 1–3 tags from that bucket ([taxonomy](taxonomy.md)), the file, the line in the new file and the severity. For a bug that spans a block, add `alt_lines` for its other key lines (for example the opening line of an effect whose closing line the fix changes). For a bug whose other end is in another changed file, add `alt_locations`. The status starts as `draft`.
3. **AI check.** `review-bench ai-check --ids <id>` gives a model the diff, the fix (or the seeding note) and the label, and asks whether the label matches the evidence, whether the bug is real and whether it is visible from the diff. Clean tasks are instead searched for any real problem. Prefer a model family that is not under test. On a disagreement, fix the label or explain in `labels.notes` why the model is wrong.
4. **Blind re-check.** At least seven days later, label the task again from the diff and the fix only, without looking at the first label. Record `labels.recheck` (date, match). It matches when bucket and file agree and lines are within 2.
5. **Accept.** Set `status: accepted` only when the AI check agrees (or the disagreement is explained) and the re-check matches. The validator enforces this.
6. **Report.** Publish the re-check agreement rate, the AI-check agreement rate and how many labels changed. After release, corrections are taken as issues and recorded.

Expect 15–30 minutes per task, plus about 5 minutes for the re-check.

## Severity

| Level | Meaning | Examples |
| --- | --- | --- |
| high | Would hurt users or the business if shipped | Crash, privacy leak, security hole, a screen unusable with a screen reader |
| medium | Real but contained | Missing translation, dropped analytics event, noticeable performance cost |
| low | Worth a comment, not a block | Minor inefficiency |

## Splits

| Split | Use |
| --- | --- |
| `dev` | Open; for development and lesson trials |
| `test` | Published; scored on the leaderboard; never used to tune prompts |
| `heldout` | Never published; checks that leaderboard scores are not overfit |

Refresh the test split about once a year and move older tasks to `dev`.

## Licences

Use only repositories whose licence allows redistribution of short excerpts. Record the source project's SPDX licence in `source.license`, then run `review-bench notices` to update [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md); a test fails if it is out of date. Seeded tasks use synthetic data only and never real personal data.
