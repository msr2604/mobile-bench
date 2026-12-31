# Leaderboard

Bench 0.8, test split, diff mode: full runs of all 81 tasks, at least 3 attempts each. Each
contributor's latest run counts once per model, and each figure is the median across contributors. Ranked by review
score, the harmonic mean of bugs found and correct approvals, so a reviewer cannot rank well by flagging everything.
Time per review is the median seconds one review took through the contributor's route (CLI, plan or API), so it
reflects the route as well as the model.
Figures are reported by the people who ran them and are not re-run or verified by the project. To add a run,
see [CONTRIBUTING.md](../CONTRIBUTING.md).

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Time per review | Contributors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| antigravity/gemini-4-hydrogen-high | 75% | 87% | 90% | 67% | 0.95 | 31 s | 1 |
| claudecode/sonnet-high | 75% | 94% | 97% | 62% | 1.06 | 14 s | 1 |
| antigravity/gemini-4-neon-high | 67% | 95% | 93% | 52% | 1.31 | 110 s | 1 |
| claudecode/opus-high | 60% | 92% | 100% | 45% | 1.55 | 14 s | 1 |
| claudecode/fable-high | 51% | 92% | 100% | 36% | 1.47 | 30 s | 1 |
| claudecode/haiku-high | 21% | 79% | 77% | 12% | 1.98 | 22 s | 1 |
