# Task format

One JSON object per line in `tasks/<framework>.jsonl`. The schema is [schema/task.schema.json](../schema/task.schema.json); `impl-bench validate` checks the rules below.

```json
{
  "id": "compose-fix-bookmark-toggle",
  "framework": "compose",
  "kind": "bug_fix",
  "split": "dev",
  "source": {"repo": "owner/app", "license": "Apache-2.0", "base_commit": "<sha>", "gold_commit": "<sha>", "app_dir": ""},
  "input": {"problem_statement": "What is wrong or missing, as a user or product manager would say it."},
  "env": {
    "toolchain": "android_gradle",
    "commands": {
      "android": {
        "setup": "optional",
        "build": "./gradlew :feature:bookmarks:compileDebugUnitTestKotlin",
        "test": "./gradlew :feature:bookmarks:testDebugUnitTest",
        "report": "feature/bookmarks/build/test-results/**/*.xml"
      }
    }
  },
  "expected": {
    "fail_to_pass": ["com.example.BookmarksViewModelTest.toggleTwiceRestoresState"],
    "pass_to_pass": ["com.example.BookmarksViewModelTest"],
    "test_files": ["feature/bookmarks/src/test/java/com/example/BookmarksViewModelTest.kt"],
    "files_changed": 2
  },
  "labels": {"created_by": "name", "verified_on": ["android"], "notes": ""}
}
```

| Field | Meaning |
| --- | --- |
| `framework` | `compose`, `android_views`, `swiftui`, `uikit`, `flutter`, `react_native` or `demo` |
| `kind` | `bug_fix`, `feature` or `refactor` |
| `split` | `dev` (free to tune on), `test` (reported), `heldout` (kept private), `demo` |
| `source.base_commit` | The commit the agent starts from, usually the parent of the fix |
| `source.gold_commit` | The real change; never shown to the agent |
| `id` | Lowercase letters, digits, `-` and `_`. It is also a folder name under `runs/` |
| `source.app_dir` | Folder that holds the app in a monorepo; commands run there. Like `test_files` and `report`, a relative path with no `..` |
| `env.commands` | One entry per platform: `android`, `ios`, or `host` (tests that need no device or platform build, such as Jest or `flutter test`) |
| `test` | The test command. `{tests}` is replaced by the test ids, if present |
| `report` | Glob for JUnit XML files. Without it, every test shares the test command's exit code, so a task with `pass_to_pass` tests must have one |
| `fail_to_pass` | Tests that fail before the change and pass after it. At least one |
| `pass_to_pass` | Tests that pass before and must still pass |
| `test_files` | Files holding the hidden tests; copied in from the real change before scoring. Files, not folders, with paths from the repository root |
| `verified_on` | Platforms where `impl-bench verify` passed. Test and held-out tasks need every listed platform |

A test id matches a JUnit test case when it equals `classname.name`, the bare `name`, or the `classname` alone (all cases in that class must pass).
