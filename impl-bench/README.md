# Implementation Bench

Can an AI coding agent implement or fix a feature in a real mobile app so that it builds and its tests pass?

> **Status: work in progress (0.1).** The harness, the agent adapters and two demo tasks work end to end. Tasks from real apps are being collected and verified; there are no results on real apps yet.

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

An attempt is **resolved** when, on every platform the task lists, the build succeeds, the tests the real change made pass, and no test that passed before breaks. Flutter and React Native tasks can list both Android and iOS, so a fix that breaks one platform fails. Details: [how it works](docs/how-it-works.md).

## Quick start

```bash
cd mobile-bench/impl-bench
python3 -m venv .venv && source .venv/bin/activate && pip install -e .   # Python 3.11+, no other dependencies
impl-bench doctor                                         # what this machine can build, which agents are installed
impl-bench demo --agent claude-code --model sonnet        # two small demo tasks, about a minute
impl-bench report
```

The demo tasks need only Node.js. They check that an agent is set up; they are not part of any result.

## Agents

Agents run through their own command-line tools, signed in with your own account.

| `--agent` | Tool | Sign-in |
| --- | --- | --- |
| `claude-code` | Claude Code (`claude -p`) | Your Claude login |
| `codex` | OpenAI Codex CLI (`codex exec`) | Your ChatGPT login |
| `gemini` | Gemini CLI (`gemini -p`) | The CLI's own sign-in or `GEMINI_API_KEY` |
| `command` | Any agent you can start from a shell | Up to the agent |

```bash
impl-bench run --split test --agent codex --model gpt-5.5 --attempts 3
```

See [docs/agents.md](docs/agents.md) for what each agent may do and how to add one, and [how it works](docs/how-it-works.md#running) for every run option.

## Tasks

One JSONL file per framework in [tasks/](tasks/): Compose, Android Views, SwiftUI, UIKit, Flutter and React Native, plus `demo`. A task joins the test split only after `impl-bench verify` shows its tests pass at the fix (three times) and fail before it, on every platform it lists. See [task format](docs/task-format.md) and [task collection](docs/task-collection.md).

## Limitations

- **No real-app tasks yet.** 0.2 adds the first verified Android tasks.
- **Unit tests only** (JVM, XCTest, `flutter test`, Jest). Instrumented and UI tests come later.
- **No sandbox.** Agents run on your machine. One with shell access could find the cached source clones, which hold the real fixes; the prompt asks it not to, but nothing enforces that. Claude Code with `--no-shell` stays in its folder. For results you publish, run agents in a virtual machine or container.
- **Codex and Gemini adapters** follow each tool's documented flags but have not been checked end to end yet.

## License

Code: [Apache-2.0](LICENSE). Tasks reference third-party repositories by commit; each task records the source licence.
