# Tasks

Only `demo.jsonl`, the synthetic demo tasks, exists so far. Real tasks will go in one file per framework: `compose.jsonl`, `android_views.jsonl`, `swiftui.jsonl`, `uikit.jsonl`, `flutter.jsonl` and `react_native.jsonl`. Format: [docs/task-format.md](../docs/task-format.md).

A task joins the test split only after `impl-bench verify` passes on every platform it lists.
