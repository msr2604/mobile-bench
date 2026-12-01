---
id: "authoring-bucket-boundary-correctness-vs-lifecycle_concurrency"
title: "Boundary between correctness and lifecycle concurrency is unclear"
scope: "authoring"
status: "proposed"
seen: 14
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: []
---

## Lesson

Reviewers put defects that the answer key files under correctness into lifecycle concurrency. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 14 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
