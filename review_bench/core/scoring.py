"""Pure scoring: match a reviewer's findings to the answer key. No model calls, no I/O."""

from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

LINE_TOLERANCE = 2
NEAR_LINE = 8  # a finding within this many lines (but outside tolerance) is a near miss


def parse_findings(text: str) -> tuple[list[dict], bool]:
    """Pull the JSON array out of a reply. Returns (findings, parsed_ok)."""
    match = re.search(r"\[.*\]", text or "", flags=re.DOTALL)
    if not match:
        return [], False
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return [], False
    if not isinstance(items, list):
        return [], False
    return [i for i in items if isinstance(i, dict)], True


def _line(finding: dict) -> int | None:
    try:
        return int(finding.get("line"))
    except (TypeError, ValueError):
        return None


def _same_file(finding: dict, expected: dict) -> bool:
    return PurePosixPath(str(finding.get("file", ""))).name == PurePosixPath(expected["file"]).name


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
    found = [i for i, e in enumerate(expected) if any(is_hit(f, e, tolerance) for f in findings)]
    agree, mismatches = [], []
    for i in found:
        cats = [f.get("category") for f in findings if is_hit(f, expected[i], tolerance)]
        if expected[i]["category"] in cats:
            agree.append(i)
        else:
            mismatches.append({"expected": i, "expected_bucket": expected[i]["category"], "given_bucket": str(cats[0])})
    unmatched = [f for f in findings if not any(is_hit(f, e, tolerance) for e in expected)]
    extra = [f for f in unmatched if any(is_also_valid(f, a, tolerance) for a in also_valid or [])]
    noise = [f for f in unmatched if f not in extra]
    near = []
    for i, e in enumerate(expected):
        if i in found:
            continue
        for f in findings:
            line = _line(f)
            if line is not None and _same_file(f, e) and tolerance < abs(line - e["line"]) <= NEAR_LINE:
                near.append({"expected": i, "kind": "line_off", "delta": line - e["line"], "expected_bucket": e["category"]})
    high = [i for i, e in enumerate(expected) if e.get("severity") == "high"]
    return {
        "recall": len(found) / len(expected) if expected else 0.0,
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
        # clean tasks (no defect): passed when the reviewer raised nothing outside also_valid
        "clean_pass": (len(noise) == 0) if not expected else None,
    }
