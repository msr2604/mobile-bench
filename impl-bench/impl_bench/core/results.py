"""Read test outcomes from JUnit XML reports, and match them to a task's test ids.

Gradle, xcodebuild (through xcbeautify or xcresulttool), `flutter test` (through junitreport), Jest (jest-junit)
and `node --test` can all write JUnit XML. A test id matches a test case when it equals
"<classname>.<name>", the bare name, or the classname (a whole class or suite).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def parse(xml_text: str) -> list[tuple[str, str, bool]]:
    """(classname, name, passed) for every test case. Skipped cases count as not passed."""
    root = ET.fromstring(xml_text)
    cases = []
    for case in root.iter("testcase"):
        bad = any(child.tag in ("failure", "error", "skipped") for child in case)
        cases.append((case.get("classname") or "", case.get("name") or "", not bad))
    return cases


def collect(workdir: Path, pattern: str) -> list[tuple[str, str, bool]]:
    cases = []
    for path in sorted(workdir.glob(pattern)):
        try:
            cases += parse(path.read_text(encoding="utf-8", errors="replace"))
        except ET.ParseError:
            continue
    return cases


def outcome(test_id: str, cases: list[tuple[str, str, bool]]) -> bool | None:
    """True if every matching case passed, False if any failed, None if no case matches."""
    hits = [ok for cls, name, ok in cases if test_id in (f"{cls}.{name}", name, cls)]
    return all(hits) if hits else None
