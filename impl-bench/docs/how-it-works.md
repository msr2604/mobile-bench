# How it works

## Scoring an attempt

1. The agent's folder is a checkout of the base commit, in the system temporary folder, with a fresh one-commit git history, so the real fix is not in its history. See [Limitations](../README.md#limitations) for what this does not prevent.
2. Everything the agent changed becomes a patch.
3. The patch is applied to a second clean export, and the hidden test files are copied in from the real fix, replacing any test edits the agent made.
4. For each platform the task lists, the setup, build and test commands run. The attempt is **resolved** when, on every platform, the build succeeds, every `fail_to_pass` test passes and every `pass_to_pass` test still passes. A test that does not run counts as not passing.

The headline number is the resolve rate over all attempts, reported per framework and per platform.

## Running

```bash
impl-bench run --split test --agent claude-code --model opus --attempts 3
impl-bench run --framework compose --platform android     # one framework, one platform
impl-bench run --ids some-task-id --keep                  # keep the checkouts to look at
```

Tasks whose toolchain this machine lacks (for example iOS tasks on Linux) are skipped and listed in the run card, which is then marked partial. Every attempt keeps the prompt, the agent's log, its patch and the test logs under `runs/<run>/<task>/<attempt>/`.

## Code layout

```
impl_bench/
  core/        tasks, toolchains, test results (JUnit XML), scoring, prompt, run cards
  workspace/   clean checkouts without history, patches, hidden tests, running build and test commands
  agents/      command-line agent adapters
  runner/      one attempt end to end; the only module that combines the others
  verify/      checks a task is real
  mine/        finds candidate tasks in a clone
  report/      Markdown tables
tasks/  demo/  environments/toolchains.toml  schema/  docs/  tests/
```

Standard library only. Each module imports only the modules listed in [tests/test_architecture.py](../tests/test_architecture.py), so pieces can be reused on their own.
