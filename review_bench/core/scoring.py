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
    line = _line(finding)
    return (
        line is not None
        and finding.get("category") == expected["category"]
        and _same_file(finding, expected)
        and abs(line - expected["line"]) <= tolerance
    )


def is_also_valid(finding: dict, item: dict, tolerance: int = LINE_TOLERANCE) -> bool:
    """A real problem the key accepts but does not require. Any bucket counts: only file and line must match."""
    line = _line(finding)
    return line is not None and _same_file(finding, item) and abs(line - item["line"]) <= tolerance


def score(expected: list[dict], findings: list[dict], parsed_ok: bool = True, tolerance: int = LINE_TOLERANCE,
          also_valid: list[dict] | None = None) -> dict:
    """Recall, noise and near misses for one task.

    also_valid: real problems that are not the point of the task. A finding that matches
    one is neither a hit nor noise, so careful reviewers are not punished for extra catches.

    near_misses explain *why* a defect was missed, for the learning loop:
    - wrong_bucket: right file and line, different bucket
    - line_off: right file and bucket, line just outside tolerance
    """
    found = [i for i, e in enumerate(expected) if any(is_hit(f, e, tolerance) for f in findings)]
    unmatched = [f for f in findings if not any(is_hit(f, e, tolerance) for e in expected)]
    extra = [f for f in unmatched if any(is_also_valid(f, a, tolerance) for a in also_valid or [])]
    noise = [f for f in unmatched if f not in extra]
    near = []
    for i, e in enumerate(expected):
        if i in found:
            continue
        for f in findings:
            line = _line(f)
            if line is None or not _same_file(f, e):
                continue
            delta = line - e["line"]
            if abs(delta) <= tolerance and f.get("category") != e["category"]:
                near.append({"expected": i, "kind": "wrong_bucket", "expected_bucket": e["category"], "given_bucket": f.get("category")})
            elif tolerance < abs(delta) <= NEAR_LINE and f.get("category") == e["category"]:
                near.append({"expected": i, "kind": "line_off", "delta": delta, "expected_bucket": e["category"]})
    high = [i for i, e in enumerate(expected) if e.get("severity") == "high"]
    return {
        "recall": len(found) / len(expected) if expected else 0.0,
        "found": found,
        "missed": [i for i in range(len(expected)) if i not in found],
        "high_total": len(high),
        "high_found": sum(1 for i in high if i in found),
        "false_positives": len(noise),
        "also_valid_found": len(extra),
        "false_positive_buckets": [str(f.get("category")) for f in noise],
        "near_misses": near,
        "parsed_ok": parsed_ok,
    }
