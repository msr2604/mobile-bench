# Collecting and labelling tasks

This guide describes how tasks are found, built and labelled. Contributions follow the same process; see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Task types

| Type | What it is | How it is scored |
| --- | --- | --- |
| Mined bug | A real pull request that introduced a bug, paired with the later commit that fixed it | Bugs found |
| Seeded bug | Synthetic code with one planted problem, for buckets that are rare in history | Bugs found |
| Clean | A merged pull request with no known defect | Correct approval: a readable reply with no finding outside `also_valid` |
| Context | A mined bug whose line is in the diff but that needs one to three other files to recognise | Bugs found, in `--context repo` runs only |

A clean task can also carry a decoy (`labels.decoy`): code that looks wrong at a glance but that the diff itself shows is correct, such as a force unwrap guarded a few lines up. Decoy tasks test whether a reviewer reads before it flags.

The target mix per framework is about 60% mined and 40% seeded bugs, plus clean tasks.

## Finding mined bugs

1. Clone a source repository into `work/` (ignored by git), ideally with `git clone --filter=blob:none`. See [sources.md](sources.md).
2. Run `review-bench mine work/<repo> --pack <pack> --since <date>` to list likely fix commits. The search strings are in `packs/<pack>/pack.json` under `miner_signals`.
3. For each candidate fix, find the commit that introduced the problem with `git log -S '<buggy line>' -- <path>`, `git blame` or `git log -L`.
4. Keep the task only if all of these hold:
   - it is a real bug, not a style change or a product decision;
   - a careful reviewer could see it from the introducing diff alone, or for context tasks from the diff plus one to three named files;
   - the introducing commit is an ordinary change, not a mass refactor, move, rename or language conversion;
   - the trimmed diff is under about 400 lines.
5. Write a spec and run `review-bench build-task <spec> --check`. It builds the task, validates it and prints the code at every labelled line. Run it again without `--check` to add the task to its pack. The spec format is documented at the top of `review_bench/mine/build.py`.

The task's description is the original commit message body, with links, sign-offs and co-author lines removed and cut to 600 characters. It is never written by the labeller, so it cannot hint at the answer.

Prefer fixes made after the training cutoff of the models under test, so the answer is less likely to be in their training data.

## Finding clean tasks

`review-bench mine-clean work/<repo> --pack <pack>` lists merged commits, at least six months old, whose files were not touched by any later fix, bug, crash or revert commit. Read each candidate in full and drop it if you see a real problem; many candidates have one. Build clean tasks with `"clean": true` and `"defects": []`, and list minor real issues as `also_valid` so that reviewers who mention them are not counted as noisy.

For a decoy task, pick a candidate with code a hasty reviewer would flag, check that the proof it is fine sits in the shown diff, and describe both in the spec's `decoy` field (file and line, what looks wrong, why it is correct). Pick decoys by reading, never by running a model under test on them: that would tune the tasks against that model.

## Full diffs

A task's `input.diff` is trimmed to the files and hunks around its labels. `review-bench full-diffs` stores the whole PR commit in `input.full_diff`, and `review-bench run --context full` reviews that instead, so the bug sits among every other change the PR made. Labels need no change, because both use the same new-file line numbers. Lockfiles, generated code, Xcode project files, binary files and translations into other languages are left out, and past 1,500 changed lines (or 2,500 lines in all) the largest unlabelled files are dropped. Tasks whose whole PR is the trimmed diff have no `full_diff`.

The code that only the full diff shows was never labelled, so `review-bench full-check` has one model search each full diff for real problems outside the key and a model from another family judge each claim. Ones both call real become `also_valid` entries in the file where they sit, so a reviewer who finds them is not counted as raising a false alarm.

## Labelling protocol

One person labels each task, working with AI assistants: in this repository the candidates were mined, read and labelled with Claude under that person's direction. Confidence comes from evidence rather than from a second rater: a bug's answer key is what the code history shows, and each label is checked twice by models before it is accepted. A clean pull request has weaker evidence: no later fix touched it, and two model searches found nothing to block.

1. Base the answer on evidence. For mined tasks the bug is what the fix commit changed; for seeded tasks it is the planted change. Do not add a bug from opinion. Record the evidence in `labels.evidence`, for example "fix_commit abc123 adds contentDescription at line 76".
2. Label it. Set the bucket (`category`), one to three tags from that bucket ([taxonomy](taxonomy.md)), the file, the new-file line and the severity. For a bug that spans a block, list its other key lines in `alt_lines`. For a bug whose other end is in another changed file, add `alt_locations`. The status starts as `draft`.
3. Run the AI check. `review-bench ai-check --ids <id>` gives a model the diff, the fix (or the seeding note) and the label, and asks whether the label matches the evidence, whether the bug is real, whether it is visible from the diff, and whether the bucket fits. Clean tasks are instead searched for any real problem. Prefer a model family that is not under test. When the model disagrees, fix the label or explain in `labels.notes` why the model is wrong.
4. Re-check blind. `review-bench recheck --ids <id>` has a fresh model session label the task again from the diff and the fix alone, without the key or the evidence note, and records `labels.recheck` (date, model and whether it matches). It matches when every key bug has a re-label in the same file, within two lines (of the line or an alt line) and in the same bucket. Clean tasks get a second clean search with `recheck --clean`, preferably by a model family other than the AI check's. A mismatch is never fixed automatically: fix the key, or keep it and explain why in `labels.notes`.
5. Accept. Set `status: accepted` only when the AI check agrees and the re-check matches, or each disagreement is explained in `labels.notes`. The validator enforces this.
6. Report the re-check agreement rate, the AI-check agreement rate and how many labels changed.

Status in 0.8: the 100 mined labels are accepted; the 16 seeded tasks (dev split only) stay drafts. Every mined label had an AI check with Claude Opus. The blind re-check (Claude Opus for bugs, Gemini 4 Hydrogen for clean pull requests) matched 39 of the 45 older bug labels: 5 differed only in the bucket, kept with a reason in `labels.notes`, and 1 needed a second fix commit to see. All 35 older clean pull requests, the 9 bug tasks added in 0.8 and the 12 decoy tasks matched. Of the 88 extra problems the full-diff search found, a second model confirmed 74; they are `also_valid` entries in 24 tasks. A later check of the 21 spots on clean pull requests that at least four of six reviewers flagged (read against each repository's code and history) found 13 real but minor problems, now `also_valid` entries, and one real bug: that pull request (a Mattermost checklist delete) was not clean and was removed. A further model audit in December 2026 judged two more clean test pull requests to contain a real bug; see [limitations](../README.md#limitations).

Expect 15 to 30 minutes per task.

## Severity

| Level | Meaning | Examples |
| --- | --- | --- |
| high | Would hurt users or the business if shipped | Crash, privacy leak, security hole, a screen unusable with a screen reader |
| medium | Real but contained | Missing translation, dropped analytics event, noticeable performance cost |
| low | Worth a comment, not a block | Minor inefficiency |

## Splits

| Split | Use |
| --- | --- |
| `dev` | Open. Used for development, lesson trials and new `also_valid` entries |
| `test` | Published and scored on the leaderboard. Its answer keys are frozen within a bench version |
| `heldout` | Planned. Will be kept outside the public repository to check that leaderboard scores are not overfit |

Changes to test answer keys, including `also_valid` and `alt_lines`, need a new bench version and fresh runs. Rescoring old runs against changed keys is not allowed for published numbers. Refresh the test split about once a year and move older tasks to `dev`.

## Licences

Use only repositories whose licence allows redistribution of short excerpts. Record the source project's SPDX licence in `source.license`, then run `review-bench notices` to update [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md); a test fails if it is out of date. Seeded tasks use synthetic data only and never real personal data.
