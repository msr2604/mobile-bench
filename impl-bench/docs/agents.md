# Agents

Every agent gets the same prompt (see `impl_bench/core/prompt.py`) and runs in a folder that holds only the task's checkout. When it exits, whatever it left in the folder is its answer.

| `--agent` | Command | Read and edit files | Shell (build, run tests) |
| --- | --- | --- | --- |
| `claude-code` | `claude -p --restricted` with Read, Edit, Write, Glob, Grep (and Bash unless `--no-shell`), MCP servers and user settings off. `ANTHROPIC_API_KEY` is removed, so your Claude login is used | Yes | Yes; off with `--no-shell` |
| `codex` | `codex exec --sandbox workspace-write`, prompt on standard input | Yes | Always, inside Codex's sandbox |
| `gemini` | `gemini --approval-mode yolo` (or `auto_edit` with `--no-shell`) | Yes | Yes; off with `--no-shell` |
| `command` | Your shell command; `{prompt_file}`, `{model}` and `{workdir}` are filled in and the prompt is also on standard input | Up to the agent | Up to the agent |

`--model` passes a model name to the tool (for example `sonnet`, `gpt-5.5`, `gemini-2.5-flash`). Leave it out to use the tool's default. The run card records the agent, model, shell setting and, for Claude Code, the exact model ids, tokens and cost the CLI reported.

## Setting up the other tools

- **Codex:** `npm install -g @openai/codex`, then run `codex` once and sign in with your ChatGPT account.
- **Gemini:** install the Gemini CLI and sign in, or set `GEMINI_API_KEY` in your own shell.

The Codex and Gemini adapters follow each tool's documented flags but have not been checked end to end yet; run `impl-bench demo` with them first.

## Adding an agent

Any agent that can be started from a shell works with `--agent command`:

```bash
impl-bench demo --agent command --command 'aider --yes --model {model} --message-file {prompt_file}' --model openrouter/some-model
```

To add a built-in adapter, add a branch to `argv()` in `impl_bench/agents/cli.py` and a line to the table above.

## Isolation

Agents run on your machine with your user's permissions. The checkout has no history of the real fix and sits in the system temporary folder, apart from the cache. An agent with shell access can still reach the network, the cached source clones in `~/.cache/impl-bench` and this bench's task files. Claude Code without a shell (`--no-shell`) is confined to its folder by `--restricted`. Run agents you do not trust, and runs whose results you publish, inside a virtual machine or container.
