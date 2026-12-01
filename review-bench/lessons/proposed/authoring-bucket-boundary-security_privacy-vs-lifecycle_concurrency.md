---
id: "authoring-bucket-boundary-security_privacy-vs-lifecycle_concurrency"
title: "Boundary between security privacy and lifecycle concurrency is unclear"
scope: "authoring"
status: "proposed"
seen: 4
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: []
---

## Lesson

Reviewers put defects that the answer key files under security privacy into lifecycle concurrency. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 4 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
