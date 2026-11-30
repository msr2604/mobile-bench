---
id: "authoring-bucket-boundary-lifecycle_concurrency-vs-performance_resources"
title: "Boundary between lifecycle concurrency and performance resources is unclear"
scope: "authoring"
status: "proposed"
seen: 4
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T214352Z-claudecode_sonnet-base:views-wikipedia-talk-draft-leak", "20261130T214425Z-claudecode_opus-base:views-wikipedia-talk-draft-leak"]
---

## Lesson

Reviewers put defects that the answer key files under lifecycle concurrency into performance resources. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 4 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
