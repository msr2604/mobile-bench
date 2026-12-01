# Tasks

One file per framework: `compose.jsonl`, `android_views.jsonl`, `swiftui.jsonl`, `uikit.jsonl`, `flutter.jsonl`, `react_native.jsonl`, and `demo.jsonl` for the synthetic demo tasks. Format: [docs/task-format.md](../docs/task-format.md).

A task joins the test split only after `impl-bench verify` passes on every platform it lists.
