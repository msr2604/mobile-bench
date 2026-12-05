# Security policy

## Reporting a vulnerability

Please do not open a public issue for security problems. Report them privately through GitHub: open the repository's Security tab and choose Report a vulnerability. Only maintainers can read the report.

Include what you found, how to reproduce it, and its impact. We aim to acknowledge reports within seven days and to keep you informed until the issue is resolved.

## Scope

In scope: the code of each benchmark in this repository (`review-bench/` and `impl-bench/`) and the repository workflows, for example a way for a shared bundle, a task file or a pull request to run code, read files outside the project, or leak secrets.

Out of scope: bugs in the open-source apps that tasks are taken from. Those bugs are already fixed upstream; that is how they became tasks. Report other problems in those apps to their own projects.

## Supported versions

Fixes are made on the `main` branch only.
