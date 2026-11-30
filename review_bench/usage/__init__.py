"""Usage: opt-in, anonymous usage pings. Standard library only; imports no other review_bench module.

Off by default. Turned on only by `review-bench usage on`, and only sends when an
endpoint is configured. DO_NOT_TRACK=1 always wins. A ping never holds code,
task content, reviewer output, file paths or API keys: only the fields in
`build_event()`. Failures are silent and never slow a run (2 s timeout).
"""
