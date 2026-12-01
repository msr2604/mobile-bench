# Changelog

## 0.1.0

First working harness.

- Task format with per-platform setup, build and test commands, JUnit XML test results, and hidden test files.
- Scoring: resolved only when every listed platform builds and all `fail_to_pass` and `pass_to_pass` tests pass.
- Agents get a history-free checkout; hidden tests replace any test edits.
- Agent adapters: Claude Code, Codex CLI, Gemini CLI and any shell command.
- `doctor`, `demo`, `run`, `report`, `tasks`, `validate`, `verify`, `mine`.
- Two synthetic demo tasks that need only Node.js.
