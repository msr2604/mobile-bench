"""Reading unified diffs. One walker is shared by the prompt (line numbers shown to the reviewer) and
the answer-key tools, so both always agree on which code sits at which new-file line."""

from __future__ import annotations

import re
from collections.abc import Iterator

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")


def lines(text: str) -> list[str]:
    """Split on "\\n" only, as git does. str.splitlines() also breaks on form feeds and Unicode line
    separators inside a line of code, which would shift every later line number."""
    out = text.split("\n")
    if out and out[-1] == "":
        out.pop()
    return [ln[:-1] if ln.endswith("\r") else ln for ln in out]


def walk(diff: str) -> Iterator[tuple[str, str | None, int | None, str]]:
    """Yield (kind, path, new_line, text) for every diff line.

    kind is "header", "hunk", "context", "added", "removed" or "other". File headers (diff --git,
    index, ---, +++, mode lines) are recognised only before the first hunk of each file, so an added
    line whose code starts with "++" is still read as code.
    """
    path, n, in_header = None, None, True
    for line in lines(diff):
        if line.startswith("diff --git "):
            path, n, in_header = None, None, True
            yield "header", path, None, line
            continue
        m = HUNK.match(line)
        if m:
            n, in_header = int(m.group(1)), False
            yield "hunk", path, None, line
            continue
        if in_header:
            if line.startswith("+++ "):
                path = line[6:].rstrip("\t") if line.startswith("+++ b/") else None  # git adds a tab after paths with spaces
            yield "header", path, None, line
            continue
        if n is None or line.startswith("\\"):
            yield "other", path, None, line
        elif line.startswith("-"):
            yield "removed", path, None, line
        else:
            yield ("added" if line.startswith("+") else "context"), path, n, line
            n += 1


def changed_files(diff: str) -> list[str]:
    return [path for kind, path, _, text in walk(diff) if kind == "header" and text.startswith("+++ b/") and path]


def new_file_lines(diff: str) -> dict[tuple[str, int], str]:
    """(path, new-file line) -> diff line, for context and added lines."""
    return {(path, n): text for kind, path, n, text in walk(diff) if kind in ("context", "added")}


def number_diff(diff: str) -> str:
    """The diff with each context and added line prefixed by its new-file line number."""
    out = []
    for kind, _, n, text in walk(diff):
        if kind in ("context", "added"):
            out.append(f"{n:>6} {text}")
        elif kind == "removed":
            out.append(f"{'':>6} {text}")
        else:
            out.append(text)
    return "\n".join(out)
