---
id: "authoring-bucket-boundary-lifecycle_concurrency-vs-correctness"
title: "Boundary between lifecycle concurrency and correctness is unclear"
scope: "authoring"
status: "proposed"
seen: 2
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T213108Z-claudecode_sonnet-base:views-wikipedia-talk-draft-leak", "20261130T213134Z-claudecode_opus-base:views-wikipedia-talk-draft-leak"]
---

## Lesson

Reviewers put defects that the answer key files under lifecycle concurrency into correctness. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 2 times at the right file and line but in the other bucket, so a real catch scored as a miss.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
