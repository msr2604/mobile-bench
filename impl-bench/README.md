# Implementation Bench

Can an AI coding agent implement or fix a feature in a real mobile app so that it builds and its tests pass?

> **Status: work in progress (0.1).** The harness, the agent adapters and two demo tasks work end to end. Tasks from real apps are being collected and verified; there are no results on real apps yet.

Each task is a change that really happened in an open-source app: the agent gets the repository at the commit before the change and a plain-language description of it. Its work is then checked with tests it never saw, the ones written with the real change. Flutter and React Native tasks can list both Android and iOS, so a fix that works on one platform and breaks the other fails.

## Quick start

```bash
cd mobile-bench/impl-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+, no other dependencies
impl-bench doctor                                         # what this machine can build, which agents are installed
impl-bench demo --agent claude-code --model sonnet        # two small demo tasks, about a minute
impl-bench report
```

The demo tasks need only Node.js. They check that an agent is set up correctly; they are not part of any result.

## Agents

Agents run through their own command-line tools, signed in with your own account. No API keys are needed for Claude Code or Codex.

| `--agent` | Tool | Sign-in |
| --- | --- | --- |
| `claude-code` | Claude Code (`claude -p`) | Your Claude login |
| `codex` | OpenAI Codex CLI (`codex exec`) | Your ChatGPT login |
| `gemini` | Gemini CLI (`gemini -p`) | The CLI's own sign-in or `GEMINI_API_KEY` |
| `command` | Any agent you can start from a shell | Up to the agent |

```bash
impl-bench run --split dev --agent codex --model gpt-5.5
impl-bench run --split dev --agent command --command 'my-agent --model {model} --task {prompt_file}' --model my-model
```

See [docs/agents.md](docs/agents.md) for what each agent may do and how to add one.

## Running

```bash
impl-bench run --split test --agent claude-code --model opus --attempts 3
impl-bench run --framework compose --platform android     # one framework, one platform
impl-bench run --ids some-task-id --keep                  # keep the checkouts to look at
```

Tasks whose toolchain this machine lacks (for example iOS tasks on Linux) are skipped and listed in the run card, which is then marked partial. Every attempt keeps the prompt, the agent's log, its patch and the test logs under `runs/<run>/<task>/<attempt>/`.

## How an attempt is scored

1. The agent's folder is a checkout of the base commit, in the system temporary folder, with a fresh one-commit git history, so the real fix is not in its history. See Limitations for what this does not prevent.
2. Everything the agent changed becomes a patch.
3. The patch is applied to a second clean export, and the hidden test files are copied in from the real fix, replacing any test edits the agent made.
4. For each platform the task lists, the setup, build and test commands run. The attempt is **resolved** when, on every platform, the build succeeds, every `fail_to_pass` test passes and every `pass_to_pass` test still passes. A test that does not run counts as not passing.

The headline number is the resolve rate over all attempts, reported per framework and per platform.

## Tasks

One JSONL file per framework in [tasks/](tasks/): `compose`, `android_views`, `swiftui`, `uikit`, `flutter`, `react_native`, plus `demo`. The format is in [docs/task-format.md](docs/task-format.md) and [schema/task.schema.json](schema/task.schema.json).

```bash
impl-bench mine --clone ~/src/nowinandroid --framework compose --repo android/nowinandroid --license Apache-2.0 --out work/drafts/compose.jsonl
impl-bench verify <task-id> --record      # tests pass at the fix (3 times), fail at the base
impl-bench validate
```

A task joins the test split only after `verify` passes on every platform it lists. See [docs/task-collection.md](docs/task-collection.md).

## Layout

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

Standard library only. Each module imports only the modules listed in [tests/test_architecture.py](tests/test_architecture.py), so pieces can be reused on their own.

## Limitations

- No tasks from real apps yet; 0.2 adds the first verified Android tasks.
- Unit tests only (JVM, XCTest, `flutter test`, Jest). Instrumented and UI tests are later.
- Agents run on your machine, not in a container. An agent with shell access can reach the network and, if it looks, the cached source clones in `~/.cache/impl-bench` and this bench's own task files, which hold the real fixes. The prompt asks agents not to look for the fix; nothing enforces it. Claude Code with `--no-shell` is confined to its folder. For results you publish, run agents in a virtual machine or container.
- The Codex and Gemini adapters follow each tool's documented flags but have not yet been checked end to end.

## License

Code: [Apache-2.0](LICENSE). Tasks reference third-party repositories by commit; each task records the source licence.
