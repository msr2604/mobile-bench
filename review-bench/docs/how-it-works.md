# How it works

The reviewer receives the pull request title, its description and the diff, with new-file line numbers. It replies with at most five findings, most important first, each with a file, line, category, severity and one-sentence reason.

## Scoring

Scoring is per task:

- A bug counts as found when one of the first five findings names a matching file path and a line within two lines of the labelled line (or of another line the key accepts for the same bug). Each finding can be credited for one bug only.
- Any finding that matches neither a bug nor a problem the key accepts as real (`also_valid`) is a false alarm. Style, naming and architecture opinions are false alarms.
- A clean task passes when the reply parses and has no false alarm.
- Bucket agreement is the share of found bugs where the reviewer chose the same bucket as the key. It does not affect whether a bug counts as found.

Each task runs three times by default, and run cards record which tasks changed outcome between attempts.

## Buckets

Every bug has one of eight buckets, refined by tags that map to Android vitals, OWASP MASVS and WCAG 2.2 ([taxonomy](taxonomy.md)):

| Bucket | Example |
| --- | --- |
| `correctness` | Off-by-one, wrong state update, a specified analytics event dropped |
| `lifecycle_concurrency` | State lost on rotation or process death, work on the main thread, races |
| `performance_resources` | Needless recomposition or re-render, slow startup, memory leaks, wake locks |
| `network_offline_data` | No handling of a lost connection, missing database migration, data loss |
| `compatibility` | API used below its minimum OS version, broken on tablets or in dark mode |
| `security_privacy` | Secrets in code, insecure storage, personal data in logs |
| `accessibility` | Icon button without a label, small touch target, text that clips at large sizes |
| `localization` | Hard-coded strings, broken plurals, right-to-left layout issues |

The test split's 40 diff-mode bugs cover five of these buckets, and most (24) are correctness bugs; repository mode adds 12 more bugs, one of them a localization bug. Accessibility bugs are only in seeded dev tasks so far, and no task covers compatibility yet.

## Running the benchmark

```bash
review-bench run --split test                         # all frameworks
review-bench run --split test --packs compose,swiftui # selected frameworks
review-bench run --split test --platform ios          # SwiftUI, UIKit, Flutter and React Native on iOS
review-bench run --split test --context full          # the whole PR instead of the trimmed diff
review-bench run --split test --context repo          # the reviewer may read the repository (claudecode/ models)
review-bench run --split test --exclude-licenses AGPL-3.0,MPL-2.0   # permissively licensed tasks only
review-bench run --model openrouter/<provider>/<model> --split test
```

Each run writes a run card to `runs/` with scores and counts, and refreshes the locally proposed lessons. You can also call Inspect directly with `inspect eval review_bench/runner/inspect_task.py -T split=test --model <model>` and then build a run card with `review-bench card <log>`.

What a run needs: `claudecode/` models need the Claude Code CLI signed in, and `antigravity/` models need Google's Antigravity CLI (`agy`) signed in with a Google AI plan. `--context repo` also needs each source repository cloned into `work/<repo name>` (see [sources](sources.md)); the reviewer gets a read-only copy at the pull request's commit, with agent instruction files such as `CLAUDE.md` and `AGENTS.md` removed.

Settings that change where files go: `CLAUDE_BIN` points to the Claude Code CLI, and `REVIEW_BENCH_SNAPSHOTS` sets where repository snapshots for `--context repo` are cached (default `~/.cache/review-bench/snapshots`).
