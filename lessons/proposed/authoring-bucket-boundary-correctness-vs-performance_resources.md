---
id: "authoring-bucket-boundary-correctness-vs-performance_resources"
title: "Boundary between correctness and performance resources is unclear"
scope: "authoring"
status: "proposed"
seen: 5
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T220459Z-claudecode_sonnet-base:flutter-immich-memory-immersive-effect", "20261130T220530Z-claudecode_opus-base:compose-wikipedia-yir-wrong-status", "20261130T220530Z-claudecode_opus-base:flutter-immich-memory-immersive-effect"]
---

## Lesson

Reviewers put defects that the answer key files under correctness into performance resources. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 5 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
