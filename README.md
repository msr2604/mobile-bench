# Mobile Review Bench

**Can an AI spot what is wrong in a mobile pull request?**

An open benchmark (private for now) for AI code reviewers on mobile apps, across Android and iOS and every major framework: Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native.

Each task is a real or seeded PR diff with known problems. The reviewer passes when it finds each problem at the right file and line, without burying it in false alarms.

Sister project: [mobile-implementation-bench](https://github.com/msr2604/mobile-implementation-bench) ("can an AI build or fix a mobile feature?").

## Why this exists

Existing mobile benchmarks test either agents that **use** a phone (Mobile-Bench, MobileAgentBench, AndroidWorld) or agents that **fix bugs** (MobileDev-Bench, Android Bench, SWE-Bench Mobile). As of Nov 2026 we found **no open benchmark for reviewing mobile PRs**, even though review is where AI tools are most widely deployed. See [related work](docs/related-work.md).

## What a reviewer is tested on

Each defect has one **bucket** and 1–3 **tags**. A defect counts as found when a finding hits its file and line, whatever bucket the reviewer gave it; recall per bucket and **bucket agreement** (how often the reviewer's bucket matches the key) are reported separately. Tags point to outside standards where one exists: Android vitals, OWASP MASVS, WCAG 2.2. Full list: [docs/taxonomy.md](docs/taxonomy.md).

| Bucket | Example problem |
| --- | --- |
| `correctness` | Off-by-one, wrong state update, a spec'd analytics event dropped |
| `lifecycle_concurrency` | State lost on rotation or process death, disk or network work on the main thread, races |
| `performance_resources` | Needless recomposition / re-render, slow startup, memory leaks, wake locks, huge assets |
| `network_offline_data` | No handling for a lost connection, no timeout, missing database migration, data loss |
| `compatibility` | API used below its minimum OS version, broken on tablets or in dark mode, denied permission not handled |
| `security_privacy` | Secrets in code, insecure storage, health or personal data in logs or analytics |
| `accessibility` | Icon button with no label, tiny touch target, text that clips at large font sizes |
| `localization` | Hard-coded user-facing strings, broken plurals, right-to-left layout issues |

Not scored: style, naming and architecture opinions. Comments like these count as noise.

## Coverage

| Framework | Android | iOS | Sample tasks today |
| --- | --- | --- | --- |
| `compose` | ✓ | | 5 |
| `android_views` | ✓ | | 2 |
| `swiftui` | | ✓ | 4 |
| `uikit` | | ✓ | 2 |
| `flutter` | ✓ | ✓ | 3 |
| `react_native` | ✓ | ✓ | 3 |

Version 1 target: **~50 tasks per framework (about 300)**, a mix of mined (real history) and seeded (planted) defects. Each answer comes from the real fix commit or the planted change, checked by an AI pass and a blind re-check a week later ([labelling protocol](docs/task-collection.md#labelling-protocol)).

## Quick start (about 5 minutes)

```bash
git clone https://github.com/msr2604/mobile-review-bench && cd mobile-review-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+

review-bench doctor       # what is ready, and how to fix what is not
review-bench init         # pick your model (and an optional judge model); writes review-bench.toml
review-bench quickstart   # 6 real bugs (one per framework) + 2 clean PRs, 1 attempt each: first results in minutes
review-bench report       # what your reviewer caught, missed, and how noisy it is
```

**Models.** Any [Inspect AI](https://inspect.aisi.org.uk) model works, e.g. `openai/<model>`, `google/<model>`, or `openrouter/<provider>/<model>` (one key, many models). With the Claude Code CLI you can use your Claude login instead of an API key: `claudecode/sonnet`, `claudecode/opus`, `claudecode/haiku`.

**Then go further:**

```bash
review-bench run --split test                     # every real task, 3 attempts each (defaults from review-bench.toml)
review-bench run --split test --packs compose     # one framework
review-bench run --split test --platform ios      # SwiftUI, UIKit, Flutter and React Native on iOS
review-bench run --split test --context repo      # the reviewer may read the app's code (claudecode/ models)
review-bench share                                # put your results on the shared leaderboard
```

Each run writes a **run card** to `runs/`, refreshes proposed **lessons**, judges new alarms on clean tasks if you set a judge model, and suggests sharing. Prefer plain Inspect? `inspect eval review_bench/runner/inspect_task.py -T packs=compose --model <model>`, then `review-bench card <log>`.

## Three kinds of task

- **Defect tasks**: a real or seeded PR with known bugs. Scored on recall (bug found at the right file and line).
- **Clean tasks** (`expected.clean`): a merged PR with no known defect. A reviewer passes by staying quiet; this measures false alarms (clean pass rate, noise per clean task).
- **Context tasks** (`needs_context`): the buggy line is in the diff, but you only see it is wrong by reading other files. Run with `--context repo`: the reviewer gets a read-only copy of the repository at the PR commit (no git history, file tools confined to that folder). Currently for `claudecode/` models.

## Use only what you need

Each framework is a **pack**: a folder of data in `packs/<id>/` (`pack.json` + `tasks.jsonl`). Select packs with `--packs`, `--platform` or `--buckets`, or copy one folder to take a framework elsewhere. Adding a framework is adding a folder.

The code is split into modules with strict boundaries that talk through files, not each other's code, so each can be split out on its own ([architecture](docs/architecture.md)):

| Module | Does | Needs |
| --- | --- | --- |
| `core` | taxonomy, packs, tasks, scoring, prompt, run cards, lesson files | Python only |
| `runner` | runs the bench, writes run cards | core, Inspect AI |
| `mine` | finds candidate fix commits and clean PRs; builds tasks from commits | core, git |
| `learn` | turns run cards into generic lessons | core |
| `label` | checks answer keys against fix commits (AI check); judges alarms on clean tasks | core, Inspect AI |
| `report` | turns a run card into a readable summary with next steps | core |
| `community` | share bundles, weekly intake, cross-user rules, leaderboard | core, `gh` (optional) |
| `flows` | the only orchestration layer: doctor, init, quickstart, the after-run loop, lesson trials | any module |
| `product` | finds pain points and opportunities, drafts the next-version plan | core |
| `maintainer` | adoption snapshots and impact report | Python, `gh` |
| `usage` | anonymous usage events (OpenTelemetry), asked once, default no | Python |

## It learns from every run, across everyone who uses it

```
your run -> run card -> lessons (automatic) -> trial: keep a lesson only if it helps on the dev split
         -> judge alarms on clean PRs (automatic, if a judge model is set)
         -> review-bench share -> GitHub issue -> weekly intake (GitHub Action) -> pull request:
              leaderboard + lessons that helped for 2+ people (and hurt nobody) + also_valid candidates
         -> next release: everyone's `--lessons` reviewer and answer keys improve
```

Lessons are worded so they help anyone (a check rejects task ids, files, lines, repos and model names). Reviewer lessons only come from dev-split evidence and only change the separately reported `--lessons` variant, so the leaderboard is never tuned on its own answers. Answer keys and scoring change only through a maintainer's pull request. Details: [learning loop](docs/learning-loop.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## It plans its own next version

`review-bench plan` gathers coverage, runs, lessons, feedback notes (`feedback/*.md`) and adoption data, lists pain points, opportunities and ways to add value, and drafts the next version. Add `--model <model>` to have an agent write the plan from the same evidence. It is a draft for a person to decide on; it never changes the bench.

## Usage data

On the first interactive command, review-bench asks once whether to share anonymous usage (default: no). If you say yes, each command sends one event: version, command, success, pack ids, model provider, task count, duration, Python version, OS and a random install id. Never code, tasks, reviewer output, file paths or keys. It never asks or sends in CI, in scripts, or with `DO_NOT_TRACK=1`. Change your answer with `review-bench usage on|off`. Details: [docs/maintaining.md](docs/maintaining.md#usage-events-opentelemetry-asked-once).

## Layout

```
packs/<framework>/           # pack.json + tasks.jsonl, data only
review_bench/<module>/       # core, runner, mine, label, learn, report, product, community, flows, maintainer, usage
review_bench/cli.py          # the review-bench command: the only file that wires modules together
lessons/                     # proposed / accepted / rejected lessons (Markdown)
leaderboard/                 # shared run summaries and LEADERBOARD.md (built by the weekly intake)
community/                   # shared judgments and also_valid candidates (built by the weekly intake)
relay/                       # Cloudflare Worker that cleans usage events and forwards them to Grafana
schema/task.schema.json      # task format
tests/                       # standard-library tests, incl. module boundary checks
docs/                        # plan, taxonomy, architecture, learning loop, task collection, related work
```

## Status

19 seeded sample tasks across all six frameworks (draft labels), runner, scorer, learning loop, planner and adoption tracking working end to end on Inspect's mock model. Not yet run against a real model. See [docs/plan.md](docs/plan.md).

## License

Code: [Apache-2.0](LICENSE). Our data (seeded tasks, answer keys, labels, lessons, docs): CC BY 4.0. Excerpts of open-source apps inside mined tasks keep their original licences; see [DATA_LICENSE.md](DATA_LICENSE.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). For permissively licensed tasks only: `--exclude-licenses AGPL-3.0`.

## Rules

- Only code from open-source repos whose licence allows it; every task records its source repo and licence.
- Seeded tasks use synthetic data only; no real personal or health data, ever.
- Test split is never used for prompt tuning. Held-out tasks stay private even after public release.
