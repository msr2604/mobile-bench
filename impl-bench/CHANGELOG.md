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

Fixes from a second review.

- Git: the harness no longer reads the user's or the machine's git settings, and builds the agent's patch from its own copy of the starting commit, so settings and hooks in the agent's `.git` are never used. Patches now apply (or fail loudly) when the temporary folder is inside a git repository.
- File names with spaces or non-ASCII letters work in `verify` and `mine`.
- Hidden test files: a git failure is an error instead of deleting the file; the executable bit is kept; a folder is refused.
- Processes: a build or test step that times out is stopped with everything it started; everything the agent started is stopped when it exits.
- An agent tool that exits with a non-zero code (or Claude Code reporting an error) is an error, not a failed attempt: left out of the resolve rate, and `run` exits with code 1.
- The agent's folder, prompt file and log no longer have the task id in their paths.
- `run`, `demo` and `verify` validate tasks first and refuse on problems. Validation checks types, ids and paths (relative, no `..`), and reports a bad JSON line instead of crashing. Nothing is resolved without `fail_to_pass` tests.
- `verify` fails when the base run times out or its setup fails (a timeout used to pass). A base that does not build still counts as failing tests, because hidden tests often cannot compile before the feature exists.
- Docs: scoring runs unsandboxed code, the `--split test` example is marked as coming, a note on Gemini CLI, and a list of known limits.

## 0.1.0

First working harness.

- Task format with per-platform setup, build and test commands, JUnit XML test results, and hidden test files.
- Scoring: resolved only when every listed platform builds and all `fail_to_pass` and `pass_to_pass` tests pass.
- Agents get a history-free checkout; hidden tests replace any test edits.
- Agent adapters: Claude Code, Codex CLI, Gemini CLI and any shell command.
- `doctor`, `demo`, `run`, `report`, `tasks`, `validate`, `verify`, `mine`.
- Two synthetic demo tasks that need only Node.js.
