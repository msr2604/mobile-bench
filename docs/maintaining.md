# Maintaining: planning and intake

## Plan the next version

```bash
review-bench plan                                   # rule-based: pain points, opportunities, value
review-bench plan --model <model>                   # plus an agent-written next-version plan
```

Drop free-text notes into `feedback/*.md` (exported issues, questions from talks, emails, with personal details removed). `feedback/` is git-ignored. Plans are saved to `runs/product/`; copy what you decide into the [roadmap](../ROADMAP.md).

## Weekly intake

`.github/workflows/intake.yml` runs `review-bench intake --from-issues` every Monday: it merges the bundles people shared, applies the cross-user rules and opens a pull request. Review it like any contribution; after merging, close the merged issues (or run intake with `--close`). See [CONTRIBUTING.md](../CONTRIBUTING.md).
