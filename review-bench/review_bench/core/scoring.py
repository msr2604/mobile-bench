"""Pure scoring: match a reviewer's findings to the answer key. No model calls, no I/O."""

from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

LINE_TOLERANCE = 2
TOP_K = 5  # only the first five findings can be credited; the prompt asks for at most five, most important first
NEAR_LINE = 8  # a finding within this many lines (but outside tolerance) is a near miss


FENCE = re.compile(r"```(?:json)?\s*(\[.*?\])\s*```", re.DOTALL)


def parse_findings(text: str) -> tuple[list[dict], bool]:
    """Pull the JSON array of findings out of a reply. Returns (findings, parsed_ok).

    A fenced ```json block wins; otherwise the first position where a JSON array decodes. Brackets
    in surrounding prose ("see [1]", "the list is []") do not break or hide the answer: an array with
    findings in it is preferred over an empty one, and an array of non-objects is not an answer."""
    text = text or ""
    decoder = json.JSONDecoder()

    def usable(items) -> list[dict] | None:
        if not isinstance(items, list):
            return None
        objects = [i for i in items if isinstance(i, dict)]
        return None if items and not objects else objects

    def first(arrays) -> tuple[list[dict], bool] | None:
        found = [a for a in arrays if a is not None]
        return (next((a for a in found if a), []), True) if found else None

    def fenced():
        for m in FENCE.finditer(text):
            try:
                yield usable(json.loads(m.group(1)))
            except (json.JSONDecodeError, RecursionError):
                continue

    def bare():
        for start in (i for i, ch in enumerate(text) if ch == "["):
            try:
                yield usable(decoder.raw_decode(text, start)[0])
            except (json.JSONDecodeError, RecursionError):
                continue

    return first(fenced()) or first(bare()) or ([], False)


def _line(finding: dict) -> int | None:
    try:
        return int(finding.get("line"))
    except (TypeError, ValueError, OverflowError):  # OverflowError: a line of 1e999 reads as infinity
        return None


def same_path(a: str, b: str) -> bool:
    """True when one path is a suffix of the other, component by component.

    "Row.kt" matches "app/src/Row.kt"; "feature/a/index.ts" does not match "feature/b/index.ts"."""
    pa, pb = PurePosixPath(str(a)).parts, PurePosixPath(str(b)).parts
    if not pa or not pb:
        return False
    k = min(len(pa), len(pb))
    return pa[-k:] == pb[-k:]


def _same_file(finding: dict, expected: dict) -> bool:
    return same_path(finding.get("file", ""), expected["file"])


def is_hit(finding: dict, expected: dict, tolerance: int = LINE_TOLERANCE) -> bool:
    """Found = right file and line. The bucket does not decide a hit: reasonable reviewers file the
    same bug differently (a leak as lifecycle or as memory). Bucket agreement is reported on its own."""
    line = _line(finding)
    if line is None:
        return False
    # alt_lines: other lines of the same construct; alt_locations: the same bug's other end in another file
    # (e.g. untrusted input parsed in one file, used unsafely in another).
    targets = [(expected["file"], n) for n in [expected["line"], *expected.get("alt_lines", [])]]
    targets += [(a["file"], a["line"]) for a in expected.get("alt_locations", [])]
    return any(_same_file(finding, {"file": f}) and abs(line - n) <= tolerance for f, n in targets)


def is_also_valid(finding: dict, item: dict, tolerance: int = LINE_TOLERANCE) -> bool:
    """A real problem the key accepts but does not require."""
    return is_hit(finding, item, tolerance)


def score(expected: list[dict], findings: list[dict], parsed_ok: bool = True, tolerance: int = LINE_TOLERANCE,
          also_valid: list[dict] | None = None) -> dict:
    """Recall, bucket agreement, noise and near misses for one task.

    also_valid: real problems that are not the point of the task. A finding that matches
    one is neither a hit nor noise, so careful reviewers are not punished for extra catches.

    bucket_mismatches: defects found at the right line but filed under another bucket (feeds
    the learning loop's bucket-boundary lessons).
    near_misses: defects missed with a finding just outside the line tolerance (kind line_off).
    """
    # One-to-one, in the reviewer's order: each of the first TOP_K findings can be credited for one
    # defect, so spraying many findings, or one vague finding between two defects, does not pay.
    # The same spot listed twice is one finding: it cannot be credited for two defects that sit close together.
    credited: dict[int, dict] = {}
    spots = set()
    for f in findings[:TOP_K]:
        spot = (str(f.get("file")), _line(f))
        if spot in spots:
            continue
        spots.add(spot)
        i = next((i for i, e in enumerate(expected) if i not in credited and is_hit(f, e, tolerance)), None)
        if i is not None:
            credited[i] = f
    found = sorted(credited)
    agree, mismatches = [], []
    for i in found:
        given = [f.get("category") for f in findings[:TOP_K] if is_hit(f, expected[i], tolerance)]
        if expected[i]["category"] in given:
            agree.append(i)
        else:
            mismatches.append({"expected": i, "expected_bucket": expected[i]["category"], "given_bucket": str(given[0])})
    # A finding on a real defect is never noise, even past TOP_K or repeated; it just earns nothing more.
    unmatched = [f for f in findings if not any(is_hit(f, e, tolerance) for e in expected)]
    extra = [f for f in unmatched if any(is_also_valid(f, a, tolerance) for a in also_valid or [])]
    noise = [f for f in unmatched if f not in extra]
    near = []  # at most one per missed defect: the closest finding just outside the tolerance
    for i, e in enumerate(expected):
        if i in found:
            continue
        deltas = [line - e["line"] for f in findings if (line := _line(f)) is not None and _same_file(f, e)
                  and tolerance < abs(line - e["line"]) <= NEAR_LINE]
        if deltas:
            near.append({"expected": i, "kind": "line_off", "delta": min(deltas, key=abs), "expected_bucket": e["category"]})
    high = [i for i, e in enumerate(expected) if e.get("severity") == "high"]
    return {
        "recall": len(found) / len(expected) if expected else None,
        "found": found,
        "missed": [i for i in range(len(expected)) if i not in found],
        "bucket_agreed": agree,
        "bucket_mismatches": mismatches,
        "high_total": len(high),
        "high_found": sum(1 for i in high if i in found),
        "false_positives": len(noise),
        "also_valid_found": len(extra),
        "false_positive_buckets": [str(f.get("category")) for f in noise],
        "near_misses": near,
        "parsed_ok": parsed_ok,
        # clean tasks (no defect): passed when the reply was readable and raised nothing outside also_valid
        "clean_pass": (parsed_ok and len(noise) == 0) if not expected else None,
    }


SPOT_LINES = 4  # alarms within the same 4-line window of a file are one spot when judging clean tasks


def spot_key(task_id: str, file: str, line: int) -> str:
    return f"{task_id}|{file}|{int(line) // SPOT_LINES}"
