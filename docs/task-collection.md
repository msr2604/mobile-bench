# Collecting and labelling tasks

## Two kinds of task

**Mined (real history).** A PR that shipped a problem, paired with the later commit that fixed it.

1. Clone a [candidate repo](candidate-repos.md) into `work/` (git-ignored).
2. Run `review-bench mine work/<repo> --pack <pack> --since <date>` to list likely fix commits. Search strings live in `packs/<pack>/pack.json` (`miner_signals`).
3. For each, find the commit that introduced the problem (`git blame` / `git log -L` on the fixed lines).
4. Keep it only if the problem is visible in that commit's diff alone, and a reviewer could reasonably have caught it.
5. Trim the diff to the files that matter (keep it under ~400 lines), record `pr_commit`, `fix_commit`, repo and licence.

**Seeded (planted).** Take a real or synthetic snippet and plant exactly one problem. Seeded tasks fill buckets that are rare in history (security_privacy, network_offline_data, compatibility) and give exact answers. Synthetic data only.

Target mix for v1: about 60% mined, 40% seeded, per framework.

**Clean (no known defect).** `review-bench mine-clean work/<repo> --pack <pack>` lists merged commits at least 6 months old whose files no later fix, bug, crash or revert commit touched. Read each in full and drop any with a real problem. Build with `"clean": true, "defects": []`; list minor real nits as `also_valid`. The AI check hunts for defects in clean tasks; a medium or high finding drops the task or becomes a label. After model runs, `review-bench adjudicate <logs>` groups every alarm raised on clean tasks by spot and has a judge model call each one real or noise; read the real ones, then `review-bench adjudicate --apply` adds them to also_valid, and `review-bench card <log> --rescore` rescores past runs against the updated keys.

**Context (needs the repository).** The buggy line is in the diff, but seeing that it is wrong needs 1-3 other files (a callee's contract, a type, a threading rule). Set `"needs_context": true` and name those files in the evidence. Diff-only runs skip these tasks; `--context repo` runs include them.

## Freshness

Use commits after the training cutoff of the models being tested where possible (`--since`). Refresh the test split once a year; keep old tasks as `dev`.

## Labelling protocol

One person labels every task. Trust comes from evidence, not from a second rater: the answer key is what the code history proves, and each label is checked twice more before it counts.

1. **Answer key from evidence.** Mined: the defect is what the later fix commit changed. Seeded: the defect is the planted change. Label only what that evidence shows; never add a defect from opinion. Write the evidence in `labels.evidence` (for example "fix_commit abc123 adds contentDescription at line 76").
2. **Label.** Bucket (`category`), 1–3 tags from that bucket ([taxonomy](taxonomy.md)), file, line (in the new file), severity. For a bug that spans a block, add `alt_lines` for its other key lines (e.g. the opening line of an effect whose closing line the fix changes). Status `draft`. For mined tasks, `review-bench build-task <spec>` builds the task and prints the code at every labelled line.
3. **AI check.** Run `review-bench ai-check --split test` (needs the source repo cloned in `work/`). It gives a model the diff, the fix (or seeding note) and the label, and ask whether the label matches the evidence. Use a model family not under test on that split where possible. Record `labels.ai_check` (model, verdict, date). On `disagree`, re-read the evidence and fix the label or write why the model is wrong in `labels.notes`.
4. **Cool-off re-check.** At least 7 days later, label the task again from the diff and fix only, without looking at the first label. Record `labels.recheck` (date, match). It matches when bucket and file agree and lines are within 2. If not, resolve it, note why, and re-check again later.
5. **Accept.** Set status `accepted` only when the AI check agrees (or the disagreement is explained) and the re-check matches. The validator enforces this.
6. **Report it honestly.** Publish the self-agreement rate from step 4, the AI-check agreement rate, and how many labels changed. After release, take corrections through GitHub issues and keep an errata log.

Track time per task. Expect 15–30 minutes, plus ~5 minutes for the re-check.

## Severity

- **high** — would hurt users or the company if shipped: privacy leak, security hole, screen unusable with a screen reader, crash.
- **medium** — real but contained: a missing translation, a dropped analytics event, a noticeable performance cost.
- **low** — worth a comment, not a block.

## Splits

- `dev` — open, for development.
- `test` — published, scored on the leaderboard.
- `heldout` — never published; used to check that leaderboard scores are not overfit.


Licences: record the source project's SPDX licence in `source.license`, then run `review-bench notices` (a test fails if THIRD_PARTY_NOTICES.md is stale).
