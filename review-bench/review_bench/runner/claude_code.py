"""Inspect model provider that runs the Claude Code CLI (`claude -p`) with your Claude login, not an API key.

    review-bench run --model claudecode/sonnet
    review-bench run --model claudecode/sonnet-high   # a -low/-medium/-high/-xhigh/-max suffix sets --effort
    inspect eval review_bench/runner/inspect_task.py --model claudecode/opus

Each call is isolated so the reviewer sees only the prompt, never this repo's answers:
- runs in a fresh empty temporary folder
- no tools (`--tools ""`), no MCP servers, no user settings, hooks or plugins, no slash commands
- replaces Claude Code's system prompt with the bench's own
- ANTHROPIC_API_KEY is removed from the environment so the CLI uses your Claude login
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile

from inspect_ai.model import (
    ChatMessage,
    GenerateConfig,
    ModelAPI,
    ModelOutput,
    ModelUsage,
    modelapi,
)

TIMEOUT_S = 600
MAX_CONNECTIONS = 3  # parallel CLI processes; keeps within subscription rate limits
_COMMON = ["--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence", "--output-format", "json"]
# Diff-only review: no tools at all, no user settings.
ISOLATION_FLAGS = ["--tools", "", "--setting-sources", "project", *_COMMON]


def claude_bin() -> str:
    path = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if not path:
        raise RuntimeError("Claude Code CLI not found; install it or set CLAUDE_BIN")
    return path


# Repo-context review: read-only file tools, confined to the snapshot folder (--restricted), no commands.
CONTEXT_FLAGS = ["--restricted", "--tools", "Read,Grep,Glob", "--allowedTools", "Read", "Grep", "Glob",
                 "--setting-sources", "project", *_COMMON, "--max-turns", "40"]


EFFORTS = ("low", "medium", "high", "xhigh", "max")


def split_effort(model: str) -> tuple[str, str | None]:
    """'sonnet-high' -> ('sonnet', 'high'); a model without an effort suffix keeps the CLI's default effort."""
    base, _, last = model.rpartition("-")
    return (base, last) if base and last in EFFORTS else (model, None)


def command(model: str, system: str, flags: list[str] | None = None) -> list[str]:
    model, effort = split_effort(model)
    return [claude_bin(), "-p", "--model", model, *(["--effort", effort] if effort else []), "--system-prompt", system,
            *(flags or ISOLATION_FLAGS)]


async def run_cli(model: str, system: str, prompt: str, cwd: str | None = None, flags: list[str] | None = None) -> dict:
    """One isolated `claude -p` call. cwd None = a fresh empty folder. Returns the CLI's JSON result."""
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    with tempfile.TemporaryDirectory(prefix="review-bench-cc-") as empty:
        proc = await asyncio.create_subprocess_exec(
            *command(model, system, flags), cwd=cwd or empty, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(prompt.encode("utf-8")), TIMEOUT_S)
        except BaseException:  # timeout or cancellation: never leave a CLI process running
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
            raise
    try:
        data = json.loads(out.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"claude CLI gave no JSON (exit {proc.returncode}): {err.decode(errors='replace')[:300]}") from exc
    if not isinstance(data, dict):
        raise TypeError(f"claude CLI gave unexpected JSON (exit {proc.returncode})")
    if data.get("is_error") or proc.returncode != 0:
        raise RuntimeError(f"claude CLI error: {str(data.get('result'))[:300]}")
    return data


def resolved_models(data: dict) -> list[str]:
    """The exact model ids the CLI used (an alias like "sonnet" moves when a new model ships)."""
    return sorted((data.get("modelUsage") or {}).keys())


def usage_of(data: dict) -> ModelUsage:
    usage = data.get("usage") or {}
    tokens_in = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    out = usage.get("output_tokens") or 0
    return ModelUsage(input_tokens=tokens_in, output_tokens=out, total_tokens=tokens_in + out)


class ClaudeCodeAPI(ModelAPI):
    def __init__(self, model_name: str, base_url: str | None = None, api_key: str | None = None,
                 config: GenerateConfig | None = None, **model_args) -> None:
        super().__init__(model_name=model_name, base_url=base_url, api_key=api_key, config=config or GenerateConfig())

    def max_connections(self) -> int:
        return MAX_CONNECTIONS

    async def generate(self, input: list[ChatMessage], tools, tool_choice, config: GenerateConfig) -> ModelOutput:
        system = "\n\n".join(m.text for m in input if m.role == "system") or "You are a helpful assistant."
        prompt = "\n\n".join(m.text for m in input if m.role != "system")
        data = await run_cli(self.model_name, system, prompt)
        output = ModelOutput.from_content(model=self.model_name, content=data.get("result") or "")
        output.usage = usage_of(data)
        output.metadata = {"cli_cost_usd": data.get("total_cost_usd"), "duration_ms": data.get("duration_ms"),
                           "resolved_models": resolved_models(data)}
        return output


@modelapi(name="claudecode")
def claudecode():
    return ClaudeCodeAPI
