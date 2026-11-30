---
id: "authoring-bucket-boundary-security_privacy-vs-lifecycle_concurrency"
title: "Boundary between security privacy and lifecycle concurrency is unclear"
scope: "authoring"
status: "proposed"
seen: 4
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T231048Z-claudecode_fable-base:flutter-immich-locked-folder-no-relock", "20261130T231048Z-claudecode_fable-base:uikit-firefox-privacy-window-async-notification", "20261130T231213Z-claudecode_opus-base:flutter-immich-locked-folder-no-relock", "20261130T231315Z-claudecode_haiku-base:uikit-firefox-privacy-window-async-notification"]
---

## Lesson

Reviewers put defects that the answer key files under security privacy into lifecycle concurrency. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 4 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
