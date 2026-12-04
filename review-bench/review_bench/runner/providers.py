"""Registers the bench's model providers (claudecode/ and antigravity/) with Inspect AI.

Named by the inspect_ai entry point in pyproject.toml, so get_model() and `inspect eval` find both anywhere.
"""

from review_bench.runner import antigravity, claude_code  # noqa: F401
