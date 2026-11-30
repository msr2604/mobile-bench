---
id: "authoring-bucket-boundary-performance_resources-vs-lifecycle_concurrency"
title: "Boundary between performance resources and lifecycle concurrency is unclear"
scope: "authoring"
status: "proposed"
seen: 6
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T231315Z-claudecode_haiku-base:uikit-firefox-js-alert-action-retain-cycle"]
---

## Lesson

Reviewers put defects that the answer key files under performance resources into lifecycle concurrency. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 6 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
