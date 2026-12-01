# Changelog

## Unreleased

Fixes from a full review.

- Agent checkouts are made in the system temporary folder, away from the cached clones; the README states what is and is not isolated.
- One failing attempt no longer stops a run: it is recorded as an error and the run card is still written.
- Checkouts use `git checkout` instead of `git archive`, so export-ignore files, symlinks and submodules match a real clone.
- Edits to tracked files that `.gitignore` also matches now reach the agent's patch.
- Tasks with `pass_to_pass` tests must give a JUnit report.
- `mine` finds pull requests merged with merge commits; draft ids include the commit.
- `report` shows only full runs by default and labels filtered or partial runs; run ids are unique.

## 0.1.0

First working harness.

- Task format with per-platform setup, build and test commands, JUnit XML test results, and hidden test files.
- Scoring: resolved only when every listed platform builds and all `fail_to_pass` and `pass_to_pass` tests pass.
- Agents get a history-free checkout; hidden tests replace any test edits.
- Agent adapters: Claude Code, Codex CLI, Gemini CLI and any shell command.
- `doctor`, `demo`, `run`, `report`, `tasks`, `validate`, `verify`, `mine`.
- Two synthetic demo tasks that need only Node.js.
