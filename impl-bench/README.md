# Implementation Bench

Can an AI coding agent implement or fix a feature in a real mobile app so that it builds and its tests pass?

> **Status: harness preview (0.1).** The harness and two small Node.js demo tasks work end to end. There are no mobile tasks and no results yet.

Each task is a change that really happened in an open-source app. The agent gets the repository at the commit before the change and a plain-language description. Its work is then checked with tests it never saw: the ones written with the real change.

## How it works

```mermaid
flowchart LR
    T["Task<br/>real change in an app"] --> C["Checkout before the change<br/>no git history"]
    C --> A["AI agent<br/>Claude Code, Codex, Gemini, ..."]
    A --> P["Agent's patch"]
    P --> V["Fresh checkout + patch<br/>+ hidden tests from the real fix"]
    V --> B{{"Build and test<br/>on every platform"}}
    B -->|all pass| OK["Resolved"]
    B -->|any fail| NO["Not resolved"]
```

An attempt is **resolved** when, on every platform the task lists, the build succeeds, the tests the real change made pass, and none of the task's listed `pass_to_pass` tests breaks. Flutter and React Native tasks can list both Android and iOS, so a fix that breaks one platform fails. Details: [how it works](docs/how-it-works.md).

## Quick start

```bash
cd mobile-bench/impl-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+, no other dependencies
impl-bench doctor                                         # what this machine can build, which agents are installed
impl-bench demo --agent claude-code --model sonnet        # two small demo tasks, about a minute; the agent gets a shell
impl-bench report
```

The demo tasks need only Node.js. They check that an agent is set up; they are not part of any result.

**Nothing here is sandboxed.** By default the agent may run shell commands on this machine as you; add `--no-shell` to let it only read and edit files. Scoring then builds and runs the code the agent wrote, and each task's setup, build and test commands, also as you. Run only tasks and agents you trust, or run inside a virtual machine or container.

## Agents

Agents run through their own command-line tools, signed in with your own account.

| `--agent` | Tool | Sign-in |
| --- | --- | --- |
| `claude-code` | Claude Code (`claude -p`) | Your Claude login |
| `codex` | OpenAI Codex CLI (`codex exec`) | Your ChatGPT login |
| `gemini` | Gemini CLI (`gemini -p`) | The CLI's own sign-in or `GEMINI_API_KEY`. Google retired Gemini CLI for personal accounts in June 2026 (Antigravity replaced it), so you need a plan that still has it |
| `command` | Any agent you can start from a shell | Up to the agent |

```bash
impl-bench run --split demo --agent codex --model gpt-5.5 --attempts 3    # works today: the demo tasks
impl-bench run --split test --agent codex --model gpt-5.5 --attempts 3    # coming with the first real tasks
```

Only the demo tasks exist so far, so `--split test` finds no tasks yet.

See [docs/agents.md](docs/agents.md) for what each agent may do and how to add one, and [how it works](docs/how-it-works.md#running) for every run option.

## Tasks

Only `demo.jsonl` exists in [tasks/](tasks/) so far. Real tasks will go in one JSONL file per framework: Compose, Android Views, SwiftUI, UIKit, Flutter and React Native. A task joins the test split only after `impl-bench verify` shows its tests pass at the fix (three times) and fail before it, on every platform it lists. See [task format](docs/task-format.md) and [task collection](docs/task-collection.md).

## Limitations

- **No real-app tasks yet.** 0.2 adds the first verified Android tasks.
- **Unit tests only** (JVM, XCTest, `flutter test`, Jest). Instrumented and UI tests come later.
- **No sandbox.** Agents run on your machine, and so do the build and the tests of the code they write. An agent with shell access could find the cached source clones, which hold the real fixes, or the hidden tests of another attempt in the shared temporary folder (when `--jobs` is above 1, or attempts are kept with `--keep`); the prompt asks it not to, but nothing enforces that. Claude Code with `--no-shell` stays in its folder. For results you publish, run agents in a virtual machine or container.
- **Codex and Gemini adapters** follow each tool's documented flags but have not been checked end to end yet.

### Known limits

Scoring replaces only the files a task lists as `test_files`. An agent can still pass without really solving the task by changing:

- other source files the tests import, such as helpers, fixtures or mocks;
- test or build configuration, so that tests are skipped or reported differently;
- `pass_to_pass` test files that the real change did not touch.

Protected paths and container runs are planned for when real tasks arrive. Until then, read `patch.diff` in the attempt folder before trusting a result.

## License

Code: [Apache-2.0](LICENSE). Tasks reference third-party repositories by commit; each task records the source licence.
