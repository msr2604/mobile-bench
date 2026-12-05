# Leaderboard

Bench 0.7, test split, diff mode: full runs of all 61 tasks only. Each contributor's latest run counts once per
model, and each figure is the median across contributors. Ranked by review score, the harmonic mean of bugs found and
correct approvals, so a reviewer cannot rank well by flagging everything. Time per review is the median seconds one
review took through the contributor's route (CLI, plan or API), so it reflects the route as well as the model.
Figures are reported by the people who ran them and are not re-run or verified by the project. To add a run,
see [CONTRIBUTING.md](../CONTRIBUTING.md).

| Model | Review score | Bugs found | Serious bugs found | Correct approvals | False alarms per task | Time per review | Contributors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| antigravity/gemini-4-hydrogen-high | 79% | 88% | 93% | 72% | 0.95 | 35 s | 1 |
| antigravity/gemini-4-neon-high | 72% | 90% | 89% | 60% | 1.29 | 139 s | 1 |
| claudecode/sonnet-high | 71% | 90% | 93% | 59% | 1.13 | 14 s | 1 |
| claudecode/sonnet | 68% | 89% | 89% | 55% | 1.15 | 11 s | 1 |
| claudecode/opus | 58% | 88% | 96% | 43% | 1.59 | 11 s | 1 |
| claudecode/opus-high | 57% | 90% | 100% | 41% | 1.58 | 14 s | 1 |
| claudecode/fable | 49% | 92% | 100% | 33% | 1.69 | 18 s | 1 |
| claudecode/fable-high | 47% | 92% | 100% | 31% | 1.57 | 31 s | 1 |
| claudecode/haiku | 34% | 73% | 74% | 22% | 2.02 | 14 s | 1 |
| claudecode/haiku-high | 27% | 79% | 81% | 16% | 1.97 | 20 s | 1 |
