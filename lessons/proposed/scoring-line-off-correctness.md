---
id: "scoring-line-off-correctness"
title: "Reviewers point a few lines off on correctness defects"
scope: "scoring"
status: "proposed"
seen: 5
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T231048Z-claudecode_fable-base:views-wikipedia-utf8-indices", "20261130T231315Z-claudecode_haiku-base:rn-bluesky-language-history-selected", "20261130T231315Z-claudecode_haiku-base:views-wikipedia-utf8-indices"]
---

## Lesson

For correctness defects, reviewers often point a few lines after the labelled line, usually at the start of the statement or block that holds the problem. Label the line a fix would change, and report file-level recall next to line-level recall.

## Why

Seen 5 times with a typical offset of 8 lines, just outside the matching tolerance.

## How to apply

Task authoring: for multi-line elements, label the line inside the element where the fix lands. Scoring: consider per-bucket tolerance.
