# How it works

## Scoring an attempt

1. The agent's folder is a checkout of the base commit, in a randomly named folder in the system temporary folder, with a fresh one-commit git history, so the real fix is not in its history. See [Limitations](../README.md#limitations) for what this does not prevent.
2. Everything the agent changed becomes a patch. The harness makes it with its own copy of the starting commit and without the user's git settings, so nothing in the agent's `.git` folder is used.
3. The patch is applied to a second clean export, and the hidden test files are copied in from the real fix, replacing any test edits the agent made.
4. For each platform the task lists, the setup, build and test commands run. The attempt is **resolved** when, on every platform, the build succeeds, every `fail_to_pass` test passes and every `pass_to_pass` test still passes. A test that does not run counts as not passing.

Step 4 builds and runs the agent's code and the task's own commands on this machine, as the current user, with no sandbox. Run only tasks and agents you trust. [Known limits](../README.md#known-limits) lists ways an agent can still pass without solving the task.

The headline number is the resolve rate over scored attempts, reported per framework and per platform. An attempt is an **error**, not a failure, when the agent tool itself broke (it exited with a non-zero code, or Claude Code reported an error) or the harness did. Errors are counted in the run card, left out of the resolve rate, and make `impl-bench run` exit with code 1.

## Running

```bash
impl-bench run --split demo --agent claude-code --model sonnet    # works today: the two demo tasks
impl-bench run --ids demo-item-count-plural --keep                # one task; keep the checkouts to look at

# Coming with the first real tasks. Until then these find no tasks:
impl-bench run --split test --agent claude-code --model opus --attempts 3
impl-bench run --framework compose --platform android             # one framework, one platform
```

`run` and `verify` first check the tasks they were given, as `impl-bench validate` does, and stop if one has a problem.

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
