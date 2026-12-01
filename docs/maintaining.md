# Maintaining: planning and adoption

## Plan the next version

```bash
review-bench plan                                   # rule-based: pain points, opportunities, value
review-bench plan --model <model>                   # plus an agent-written next-version plan
review-bench plan --snapshots ~/.review-bench-maintainer/snapshots   # include adoption data
```

Drop free-text notes into `feedback/*.md` (exported issues, questions from talks, emails, with personal details removed). `feedback/` is git-ignored. Plans are saved to `runs/product/`; copy what you decide into [plan.md](plan.md).

## Track adoption

Data stays outside the repo in `MAINTAINER_HOME` (default `~/.review-bench-maintainer`).

```bash
export GH_BIN=$(which gh)            # if gh is not on PATH
review-bench maintainer collect      # one snapshot: GitHub (stars, forks, traffic, referrers, outside PRs and issues),
                                     # PyPI, Hugging Face, citations; whatever config.json lists
review-bench maintainer report       # writes impact-report.md from all snapshots + adopters.md
```

- GitHub keeps traffic for **14 days only**: run `review-bench maintainer schedule` once to collect daily (macOS LaunchAgent; prints a cron line elsewhere). `schedule-status` and `unschedule` manage it.
- `config.json` is created on first run: set `pypi_package`, `hf_dataset` and `arxiv_ids` as they come to exist.
- `adopters.md` is the hand-kept log for things no API sees: teams using it, papers citing it, talks, articles, leaderboard submissions, tool makers quoting results. Keep a link or file as proof for each.
- A source that fails is recorded under `errors` in the snapshot. Values are never estimated.

## Usage events (OpenTelemetry, asked once)

On the first interactive command, `review-bench` asks once whether to share anonymous usage. Default is no. It never asks or sends in CI, in scripts (no terminal), with `DO_NOT_TRACK=1`, or before an endpoint exists. People change their answer with `review-bench usage on|off`; `review-bench usage status` shows the state.

Each command (except `usage` and `maintainer`) sends one OpenTelemetry log event: version, command, ok, pack ids, model provider, task count, duration, Python version, OS, and a random install id. Never code, tasks, reviewer output, paths, keys or anything about the person.

Events go to the relay in [relay/](../relay/README.md), which cleans them and forwards to Grafana Cloud. That page has the setup steps and Grafana queries (events per day, unique installs, providers, failure rate, versions).
