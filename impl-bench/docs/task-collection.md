# Collecting tasks

## What makes a good task

- A merged change in an open-source app whose licence allows it ([candidates](candidate-repos.md)).
- It changes app code and tests together, and the tests fail before the change and pass after it.
- The problem can be described without giving away the code: what a user or product manager would report.
- It touches 1 to 5 app files. Larger changes go into a separate hard slice.
- It needs unit tests only (JVM, XCTest, `flutter test`, Jest) for now.

## Steps

1. **Find candidates.** Clone the app and run `impl-bench mine --clone <path> --framework <fw> --repo <owner/name> --license <spdx> --out work/drafts/<fw>.jsonl`. It lists commits that change test code and 1 to 5 app files, as draft tasks.
2. **Write the problem statement.** Replace the commit message with a plain description of the behaviour. No file names, function names or hints about the fix unless the original issue had them.
3. **Fill in the commands.** Read the repository's own CI configuration for the build and test commands and toolchain versions. Point `report` at the JUnit XML the test tool writes.
4. **Pick the tests.** `fail_to_pass`: the tests the change added or fixed. `pass_to_pass`: nearby tests that already pass, usually the rest of the same test class.
5. **Verify.** `impl-bench verify <id> --record` on every platform. It runs the tests three times at the real change to catch flaky tests, then once at the base commit with the hidden tests in place.
6. **Second review.** Someone else reads the problem statement and confirms the task is solvable without seeing the real change.

## Freshness

Prefer changes merged after the training cutoff of the models being tested. Keep a private held-out split, and refresh the test split each year.
