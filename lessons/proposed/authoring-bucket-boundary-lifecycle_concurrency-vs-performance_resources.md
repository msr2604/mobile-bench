---
id: "authoring-bucket-boundary-lifecycle_concurrency-vs-performance_resources"
title: "Boundary between lifecycle concurrency and performance resources is unclear"
scope: "authoring"
status: "proposed"
seen: 19
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T231048Z-claudecode_fable-base:uikit-ddg-location-services-enabled-main-thread", "20261130T231048Z-claudecode_fable-base:views-wikipedia-talk-draft-leak", "20261130T231133Z-claudecode_sonnet-base:uikit-ddg-location-services-enabled-main-thread", "20261130T231133Z-claudecode_sonnet-base:views-wikipedia-talk-draft-leak", "20261130T231213Z-claudecode_opus-base:uikit-ddg-location-services-enabled-main-thread", "20261130T231213Z-claudecode_opus-base:views-wikipedia-talk-draft-leak", "20261130T231315Z-claudecode_haiku-base:uikit-ddg-location-services-enabled-main-thread"]
---

## Lesson

Reviewers put defects that the answer key files under lifecycle concurrency into performance resources. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 19 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
