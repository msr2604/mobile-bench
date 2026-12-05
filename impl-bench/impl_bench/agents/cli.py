"""Coding agents driven through their own command-line tools, each signed in with the user's own account.

    claude-code   Claude Code (`claude -p`), uses your Claude login; ANTHROPIC_API_KEY is removed
    codex         OpenAI Codex CLI (`codex exec`), uses your ChatGPT login or its own configuration
    gemini        Gemini CLI (`gemini -p`), uses its own sign-in or GEMINI_API_KEY
    command       any other agent: a shell command template with {prompt_file}, {model} and {workdir}

The agent runs in a folder holding only the task's checkout. With shell access it can build and run tests;
without it, only read and edit files (Claude Code and Gemini honour this; Codex always has a sandboxed shell).
An agent must exit with code 0 when it has finished; any other exit code is treated as a broken run, not as a
failed attempt.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TIMEOUT_S = 1800
BINARIES = {"claude-code": "claude", "codex": "codex", "gemini": "gemini"}
TESTED = {"claude-code", "command"}  # adapters checked end to end; the others follow each CLI's documented flags


@dataclass
class Agent:
    kind: str                 # claude-code, codex, gemini or command
    model: str = ""
    shell: bool = True
    command: str = ""         # for kind == "command"
    timeout: int = DEFAULT_TIMEOUT_S

    @property
    def label(self) -> str:
        return f"{self.kind}/{self.model}" if self.model else self.kind


@dataclass
class AgentResult:
    exit_code: int | None
    seconds: float
    timed_out: bool = False
    details: dict = field(default_factory=dict)  # cost, tokens, resolved models when the CLI reports them


def available(kind: str) -> bool:
    return kind == "command" or bool(shutil.which(BINARIES[kind]))


def argv(agent: Agent, prompt_file: Path, workdir: Path) -> tuple[list[str] | str, bool]:
    """The command to run and whether the prompt goes on stdin."""
    if agent.kind == "claude-code":
        tools = "Read,Edit,Write,Glob,Grep" + (",Bash" if agent.shell else "")
        cmd = [os.environ.get("CLAUDE_BIN") or "claude", "-p", "--restricted", "--tools", tools,
               "--allowedTools", *tools.split(","), "--permission-mode", "acceptEdits", "--strict-mcp-config",
               "--disable-slash-commands", "--no-session-persistence", "--output-format", "json"]
        return cmd + (["--model", agent.model] if agent.model else []), True
    if agent.kind == "codex":
        cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write"]
        return cmd + (["--model", agent.model] if agent.model else []) + ["-"], True
    if agent.kind == "gemini":
        # auto_edit approves file edits only; in headless mode anything else (shell) is refused.
        cmd = ["gemini", "--approval-mode", "yolo" if agent.shell else "auto_edit"]
        cmd += (["--model", agent.model] if agent.model else [])
        return cmd + ["--prompt", prompt_file.read_text(encoding="utf-8")], False
    if agent.kind == "command":
        if not agent.command:
            raise ValueError("the command agent needs --command")
        cmd = agent.command
        for key, value in (("prompt_file", str(prompt_file)), ("model", agent.model), ("workdir", str(workdir))):
            cmd = cmd.replace("{" + key + "}", shlex.quote(value))
        return cmd, True
    raise ValueError(f"unknown agent {agent.kind!r}; choose claude-code, codex, gemini or command")


def run(agent: Agent, prompt: str, workdir: Path, log_path: Path) -> AgentResult:
    prompt_file = log_path.parent / "prompt.md"
    prompt_file.write_text(prompt, encoding="utf-8")
    cmd, stdin = argv(agent, prompt_file, workdir)
    env = dict(os.environ)
    if agent.kind == "claude-code":
        env.pop("ANTHROPIC_API_KEY", None)
    start = time.monotonic()
    with log_path.open("wb") as log:
        proc = subprocess.Popen(cmd, shell=isinstance(cmd, str), cwd=workdir, env=env,
                                stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            proc.communicate(prompt.encode("utf-8") if stdin else None, timeout=agent.timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            _kill(proc)  # after a normal exit too: nothing the agent started may still run while its work is scored
    result = AgentResult(None if timed_out else proc.returncode, time.monotonic() - start, timed_out)
    if agent.kind == "claude-code":
        result.details = claude_details(log_path)
    return result


def failure(result: AgentResult) -> str | None:
    """Why a run says nothing about the agent's work: the tool crashed or could not start (sign-in, rate limit,
    wrong flags). None after a normal exit, and after a timeout, whose unfinished work is still scored."""
    if result.timed_out:
        return None
    if result.exit_code != 0:
        return f"the agent exited with code {result.exit_code} (see agent.log)"
    if result.details.get("is_error"):
        return "the agent reported an error (see agent.log)"
    return None


def _kill(proc: subprocess.Popen) -> None:
    """Stop the agent and anything it started (builds, test runners)."""
    try:
        os.killpg(proc.pid, 9)
    except (ProcessLookupError, PermissionError):
        proc.kill()
    proc.wait()


def claude_details(log_path: Path) -> dict:
    try:
        data = json.loads(log_path.read_text(encoding="utf-8", errors="replace"))
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(data, dict):
        return {}
    usage = data.get("usage") or {}
    return {
        "cost_usd": data.get("total_cost_usd"),
        "turns": data.get("num_turns"),
        "is_error": data.get("is_error"),
        "input_tokens": sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                         "cache_read_input_tokens")),
        "output_tokens": usage.get("output_tokens"),
        "resolved_models": sorted((data.get("modelUsage") or {}).keys()),
    }
