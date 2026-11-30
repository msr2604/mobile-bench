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

- GitHub keeps traffic for **14 days only**: collect at least weekly, ideally daily (cron or a scheduled GitHub Action in a private repo).
- `config.json` is created on first run: set `pypi_package`, `hf_dataset` and `arxiv_ids` as they come to exist.
- `adopters.md` is the hand-kept log for things no API sees: teams using it, papers citing it, talks, articles, leaderboard submissions, tool makers quoting results. Keep a link or file as proof for each.
- A source that fails is recorded under `errors` in the snapshot. Values are never estimated.

## Usage pings (opt-in)

Off by default. `review-bench usage on --endpoint <url>` turns them on for one install; `DO_NOT_TRACK=1` always turns them off. A ping holds only: version, command, ok, pack ids, model provider, task count, duration, Python version and OS, plus a random install id. No endpoint is set up yet.
