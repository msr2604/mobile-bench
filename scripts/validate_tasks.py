"""Validate every task file. Exits non-zero on problems so CI fails.

Usage: python3 scripts/validate_tasks.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from review_bench.tasks import FRAMEWORKS, load_tasks, validate_task  # noqa: E402


def main() -> int:
    tasks = load_tasks()
    failures, seen = 0, set()
    for t in tasks:
        problems = validate_task(t)
        if t.get("id") in seen:
            problems.append(f"duplicate id '{t.get('id')}'")
        seen.add(t.get("id"))
        for p in problems:
            print(f"tasks/{t['_file']}:{t['_line']} [{t.get('id')}] {p}")
            failures += 1

    by_fw = Counter(t.get("framework") for t in tasks)
    by_cat = Counter(d["category"] for t in tasks for d in t.get("expected", {}).get("defects", []))
    by_split = Counter(t.get("split") for t in tasks)
    by_status = Counter(t.get("labels", {}).get("status", "draft") for t in tasks)
    print("\nTasks per framework:", {fw: by_fw.get(fw, 0) for fw in FRAMEWORKS})
    print("Defects per category:", dict(by_cat))
    print("Tasks per split:", dict(by_split))
    print("Label status:", dict(by_status))
    if failures:
        print(f"\n{failures} problem(s) found")
        return 1
    print(f"\nAll {len(tasks)} tasks valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
