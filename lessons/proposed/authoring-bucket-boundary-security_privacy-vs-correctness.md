---
id: "authoring-bucket-boundary-security_privacy-vs-correctness"
title: "Boundary between security privacy and correctness is unclear"
scope: "authoring"
status: "proposed"
seen: 5
first_seen: "2026-11-30"
last_seen: "2026-11-30"
source_splits: ["test"]
evidence: ["20261130T231048Z-claudecode_fable-base:rn-mattermost-preauth-secret-keychain-scope", "20261130T231213Z-claudecode_opus-base:rn-mattermost-preauth-secret-keychain-scope", "20261130T231315Z-claudecode_haiku-base:rn-mattermost-preauth-secret-keychain-scope"]
---

## Lesson

Reviewers put defects that the answer key files under security privacy into correctness. Make the bucket definitions say which bucket owns this kind of defect, and pick tags that make the choice obvious.

## Why

Seen 5 times: the reviewer found the defect at the right line but filed it under the other bucket, which lowers bucket agreement.

## How to apply

Taxonomy docs and labelling: add a one-line rule for this boundary; re-check tasks on the boundary.
