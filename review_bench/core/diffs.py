"""Reading unified diffs: which code sits at each new-file line."""

from __future__ import annotations

import re

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")


def changed_files(diff: str) -> list[str]:
    return [line[6:].rstrip("\t") for line in diff.splitlines() if line.startswith("+++ b/")]


def new_file_lines(diff: str) -> dict[tuple[str, int], str]:
    """(path, new-file line) -> diff line, for context and added lines."""
    lines, path, n = {}, None, None
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            path, n = line[6:].rstrip("\t"), None  # git adds a tab after paths that contain spaces
            continue
        m = HUNK.match(line)
        if m:
            n = int(m.group(1))
            continue
        if n is None or line.startswith(("-", "diff --git", "--- ", "\\")):
            continue
        lines[(path, n)] = line
        n += 1
    return lines
