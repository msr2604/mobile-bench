## What and why

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] Inside `review-bench/`: `python -m unittest discover -s tests -t .` and `python -m review_bench validate` pass
- [ ] New tasks: built with `review-bench build-task`, AI-checked, `review-bench notices` run
- [ ] Docs and the bench's CHANGELOG.md updated for user-visible changes
- [ ] Bench version bumped if scoring or splits changed
