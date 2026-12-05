"""Turn test outcomes into a verdict.

A platform is resolved when the build succeeded, every fail_to_pass test passed and every pass_to_pass test
still passed. A test that did not run counts as not passed, and with no fail_to_pass tests nothing is resolved.
An attempt is resolved when every platform it ran on is resolved.
"""

from __future__ import annotations

OK = "ok"  # setup, build and the test command ran (the test command may exit non-zero when tests fail)


def platform_verdict(status: str, f2p: dict[str, bool | None], p2p: dict[str, bool | None]) -> dict:
    f2p_passed = sum(1 for v in f2p.values() if v)
    broken = sorted(k for k, v in p2p.items() if not v)
    return {
        "status": status,
        "resolved": status == OK and bool(f2p) and f2p_passed == len(f2p) and not broken,
        "fail_to_pass_passed": f2p_passed,
        "fail_to_pass_total": len(f2p),
        "pass_to_pass_broken": broken,
    }


def attempt_resolved(platforms: dict[str, dict]) -> bool:
    return bool(platforms) and all(v["resolved"] for v in platforms.values())
