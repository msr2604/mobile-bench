"""Toolchains from environments/toolchains.toml, and whether this machine has them."""

from __future__ import annotations

import platform as _platform
import shutil
import tomllib

from impl_bench.core import paths


def load() -> dict[str, dict]:
    with paths.TOOLCHAINS.open("rb") as f:
        return tomllib.load(f)


def names() -> set[str]:
    return set(load())


def missing(toolchain: str, platform: str) -> list[str]:
    """What this machine lacks to run a task's tests on one platform; empty when it can run them."""
    tc = load().get(toolchain)
    if tc is None:
        return [f"unknown toolchain '{toolchain}'"]
    gaps = []
    if platform == "ios" and _platform.system() != "Darwin":
        gaps.append("macOS (iOS builds need Xcode)")
    tools = list(tc.get("requires", [])) + list(tc.get(f"requires_{platform}", []))
    gaps += [tool for tool in tools if not shutil.which(tool)]
    return gaps
