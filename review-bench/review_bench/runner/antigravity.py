"""Inspect model provider that runs the Antigravity CLI (`agy -p`) with your Google sign-in, not an API key.

    review-bench run --model antigravity/gemini-4-neon-high

Google replaced Gemini CLI with Antigravity CLI for personal Google accounts (Google AI Pro and Ultra).

Each call is isolated so the reviewer sees only the prompt, never this repo's answers:
- runs in a fresh empty temporary folder
- read-only plan mode, sandboxed terminal
- unknown models fail instead of falling back, and each call records the model the CLI reports

Antigravity has no way to replace its own system prompt, so the bench's system prompt is sent at the top
of the message instead. This differs from the claudecode/ provider; results should say so.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile

from inspect_ai.model import ChatMessage, GenerateConfig, ModelAPI, ModelOutput, ModelUsage, modelapi

TIMEOUT_S = 600
MAX_CONNECTIONS = 1  # one CLI process at a time: parallel calls came back empty more often
EMPTY_RETRIES = 2
TRANSIENT_RETRIES = 3
TIMEOUT_RETRIES = 1  # a review still running after TIMEOUT_S is retried once, then scored as no reply
QUOTA_WAIT_S = 15 * 60
QUOTA_WAITS = 24  # up to 6 hours
# stream-json, not json: with json, agy 1.5.21 often returns an empty response for long reviews.
# No --disable-slash-commands: agy ignores --mode plan when it is set. The message never starts with "/".
FLAGS = ["--mode", "plan", "--sandbox", "--output-format", "stream-json",
         "--print-timeout", f"{TIMEOUT_S}s"]
_DROP_ENV = {"GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_CLOUD_PROJECT", "GOOGLE_APPLICATION_CREDENTIALS"}


def agy_bin() -> str:
    path = os.environ.get("AGY_BIN") or shutil.which("agy") or os.path.expanduser("~/.local/bin/agy")
    if not os.path.exists(path):
        raise RuntimeError("Antigravity CLI not found; install it from https://antigravity.google/download or set AGY_BIN")
    return path


def command(model: str, text: str) -> list[str]:
    # agy ignores stdin in print mode, so the whole message goes in the --print argument.
    return [agy_bin(), "--model", model, *FLAGS, "--print", text]


# agy cannot switch its tools off, and a blocked tool call ends the turn with no reply. Claude's provider
# has no tools at all, so this note only tells the model what the other providers already enforce.
NO_TOOLS = ("You have no file, command or browser access in this session. Do not call any tools. "
            "Answer only from the pull request below.")


def message(system: str, prompt: str) -> str:
    return f"<instructions>\n{system}\n\n{NO_TOOLS}\n</instructions>\n\n{prompt}"


async def run_cli(model: str, system: str, prompt: str) -> dict:
    """One isolated `agy -p` call in a fresh empty folder. Returns the CLI's JSON result."""
    env = {k: v for k, v in os.environ.items() if k not in _DROP_ENV}
    with tempfile.TemporaryDirectory(prefix="review-bench-agy-") as empty:
        proc = await asyncio.create_subprocess_exec(
            *command(model, message(system, prompt)), cwd=empty, env=env,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), TIMEOUT_S + 30)
        except BaseException:  # timeout or cancellation: never leave a CLI process running
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
            raise
    data = None
    for line in reversed(out.decode("utf-8", errors="replace").splitlines()):  # the final "result" event
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("event") == "result":
            data = event.get("result")
            break
    if isinstance(data, dict) and not (data.get("response") or "").strip():
        # keep agy's own step events (not text deltas) to explain empty replies
        steps = [ln[:300] for ln in out.decode("utf-8", errors="replace").splitlines()
                 if '"step_update"' in ln and '"text_delta"' not in ln][-6:]
        data["empty_debug"] = {"steps": steps, "stderr": err.decode(errors="replace")[-300:]}
    if not isinstance(data, dict):
        raise RuntimeError(f"agy gave no JSON (exit {proc.returncode}): {err.decode(errors='replace')[:300]}")
    if data.get("status") != "SUCCESS" or proc.returncode != 0:
        raise RuntimeError(f"agy error ({data.get('status')}): {str(data.get('error'))[:200]}")
    return data


def usage_of(data: dict) -> ModelUsage:
    u = data.get("usage") or {}
    tokens_in = (u.get("input_tokens") or 0) + (u.get("cache_read_tokens") or 0)
    out = (u.get("output_tokens") or 0) + (u.get("thinking_tokens") or 0)
    return ModelUsage(input_tokens=tokens_in, output_tokens=out, total_tokens=tokens_in + out)


class AntigravityAPI(ModelAPI):
    def __init__(self, model_name: str, base_url: str | None = None, api_key: str | None = None,
                 config: GenerateConfig | None = None, **model_args) -> None:
        super().__init__(model_name=model_name, base_url=base_url, api_key=api_key, config=config or GenerateConfig())

    def max_connections(self) -> int:
        return MAX_CONNECTIONS

    async def _call(self, system: str, prompt: str) -> dict:
        """run_cli, retried when agy briefly loses the plan's model list, and waiting out a used-up 5-hour limit."""
        quota_waits = glitches = timeouts = 0
        waited = 0.0  # seconds spent waiting, kept out of the time per review
        while True:
            try:
                return {**await run_cli(self.model_name, system, prompt), "waited_s": waited}
            except (RuntimeError, TimeoutError) as exc:
                text = str(exc).lower()
                if isinstance(exc, TimeoutError) or "timeout" in text:
                    if timeouts < TIMEOUT_RETRIES:
                        timeouts += 1
                        continue
                    return {"response": "", "timed_out": True, "waited_s": waited}  # one slow review must not stop a run of hundreds
                if any(k in text for k in ("quota", "exhausted", "rate limit", "429")) and quota_waits < QUOTA_WAITS:
                    quota_waits += 1  # the 5-hour limit ran out: wait for it to refill rather than fail the run
                    await asyncio.sleep(QUOTA_WAIT_S)
                    waited += QUOTA_WAIT_S
                elif "invalid model selection" in text and glitches < TRANSIENT_RETRIES:
                    glitches += 1
                    await asyncio.sleep(60 * glitches)
                    waited += 60 * glitches
                else:
                    raise

    async def generate(self, input: list[ChatMessage], tools, tool_choice, config: GenerateConfig) -> ModelOutput:
        system = "\n\n".join(m.text for m in input if m.role == "system") or "You are a helpful assistant."
        prompt = "\n\n".join(m.text for m in input if m.role != "system")
        data = await self._call(system, prompt)
        waited, retried = data.get("waited_s", 0.0), 0
        while not data.get("timed_out") and not (data.get("response") or "").strip() and retried < EMPTY_RETRIES:  # agy sometimes ends a turn with no text
            retried += 1
            await asyncio.sleep(60 * retried)
            data = await self._call(system, prompt)
            waited += 60 * retried + data.get("waited_s", 0.0)
        output = ModelOutput.from_content(model=self.model_name, content=data.get("response") or "")
        output.usage = usage_of(data)
        output.metadata = {"duration_s": data.get("duration_seconds"), "num_turns": data.get("num_turns"),
                           "retried_empty": retried, "timed_out": bool(data.get("timed_out")), "waited_s": waited,
                           "empty_debug": data.get("empty_debug"),
                           "resolved_models": [data["model"]] if data.get("model") else [self.model_name]}
        return output


@modelapi(name="antigravity")
def antigravity():
    return AntigravityAPI
