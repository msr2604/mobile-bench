"""The instructions every agent gets. Kept short and identical across agents."""

from __future__ import annotations

from impl_bench.core.tasks import LABELS, platforms

PLATFORM_NAMES = {"android": "Android", "ios": "iOS", "host": "the development machine"}


def build(task: dict) -> str:
    src, inp = task["source"], task["input"]
    where = f" The app lives in the `{src['app_dir']}` folder." if src.get("app_dir") else ""
    parts = [
        f"You are working on a {LABELS[task['framework']]} app. Its repository is checked out in the current folder.{where}",
        "",
        "## Task",
        "",
        inp["problem_statement"].strip(),
    ]
    if inp.get("spec"):
        parts += ["", "## Details", "", inp["spec"].strip()]
    targets = ", ".join(PLATFORM_NAMES[p] for p in platforms(task))
    parts += [
        "",
        "## How your work is checked",
        "",
        f"Hidden tests run on {targets} after you finish. The changes you leave in this folder are your answer.",
        "- Change the app code; do not edit or delete existing tests to make them pass.",
        "- Keep the change focused on the task.",
        "- You may build and run tests if the tools are available. Do not look for the fix online.",
    ]
    return "\n".join(parts) + "\n"
