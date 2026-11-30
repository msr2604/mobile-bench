# Collecting and labelling tasks

## Two kinds of task

**Mined (real history).** A PR that shipped a problem, paired with the later commit that fixed it.

1. Clone a [candidate repo](candidate-repos.md) into `work/` (git-ignored).
2. Run `scripts/mine_fix_commits.py work/<repo> --framework <fw> --since <date>` to list likely fix commits.
3. For each, find the commit that introduced the problem (`git blame` / `git log -L` on the fixed lines).
4. Keep it only if the problem is visible in that commit's diff alone, and a reviewer could reasonably have caught it.
5. Trim the diff to the files that matter (keep it under ~400 lines), record `pr_commit`, `fix_commit`, repo and licence.

**Seeded (planted).** Take a real or synthetic snippet and plant exactly one problem. Seeded tasks fill buckets that are rare in history (security_privacy, network_offline_data, compatibility) and give exact answers. Synthetic data only.

Target mix for v1: about 60% mined, 40% seeded, per framework.

## Freshness

Use commits after the training cutoff of the models being tested where possible (`--since`). Refresh the test split once a year; keep old tasks as `dev`.

## Labelling protocol

1. **Labeller** writes the task: bucket (`category`), 1–3 tags from that bucket ([taxonomy](taxonomy.md)), file, line (in the new file), severity.
2. **Reviewer** (a second person) checks it without seeing the labeller's notes, then compares. Disagreements go to a third person.
3. A task is accepted only when both agree on bucket and file, and lines are within 2.
4. Track time per task. Expect 15–30 minutes.

## Severity

- **high** — would hurt users or the company if shipped: privacy leak, security hole, screen unusable with a screen reader, crash.
- **medium** — real but contained: a missing translation, a dropped analytics event, a noticeable performance cost.
- **low** — worth a comment, not a block.

## Splits

- `dev` — open, for development.
- `test` — published, scored on the leaderboard.
- `heldout` — never published; used to check that leaderboard scores are not overfit.
