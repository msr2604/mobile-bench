"""Read test outcomes from JUnit XML reports, and match them to a task's test ids.

Gradle, xcodebuild (through xcbeautify or xcresulttool), `flutter test` (through junitreport), Jest (jest-junit)
and `node --test` can all write JUnit XML. A test id matches a test case when it equals
"<classname>.<name>", the bare name, or the classname (a whole class or suite).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def parse(xml_text: str) -> list[tuple[str, str, bool]]:
    """(classname, name, passed) for every test case. Skipped cases count as not passed.

    Some tools put the suite name only on the enclosing <testsuite> (older Node, Jest), so a case inside a suite
    is also listed under that suite's name.
    """
    cases = []

    def walk(node, suite: str | None) -> None:
        for child in node:
            if child.tag == "testsuite":
                walk(child, child.get("name") or suite)
            elif child.tag == "testcase":
                ok = not any(c.tag in ("failure", "error", "skipped") for c in child)
                name, cls = child.get("name") or "", child.get("classname") or ""
                cases.append((cls, name, ok))
                if suite and suite != cls:
                    cases.append((suite, name, ok))

    root = ET.fromstring(xml_text)
    walk([root] if root.tag != "testsuites" else root, None)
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
