# Related work

How Mobile Review Bench relates to other benchmarks and tools. Last reviewed November 2026; figures come from the linked pages and change often, so check the sources before quoting them.

## Benchmarks for agents that write mobile code

| Name | Platforms / frameworks | What it measures | Open? |
| --- | --- | --- | --- |
| [MobileDev-Bench](https://mobiledev-bench.github.io/) ([paper](https://arxiv.org/html/2603.24946)) | Android (Kotlin/Java), React Native, Flutter | ~400 real issue-resolution tasks from production apps; Docker harness. Frontier models resolve ~4%; fault localisation is the bottleneck; 0% on 6+ file changes | Yes, CC BY 4.0 |
| [Android Bench](https://developer.android.com/bench) (Google, [v2 method](https://developer.android.com/bench/methodology/2)) | Android | v1: 100 real Android PRs (saturated near 90%). v2 (Sep 2026): 30 long-horizon tasks (upgrades, features, apps from scratch, Flutter/RN to native Android) in containerised virtual devices, 5 runs per task; best pass rate ~40%. Checks UI with `dumpsys accessibility` | Method public; task availability unconfirmed |
| [SWE-Bench Mobile](https://arxiv.org/abs/2602.09540) | iOS (Swift/Objective-C) | Tasks from a production iOS codebase with PRDs and Figma designs; best configuration ~12% | Hosted only |
| [Kotlin Benchmark](https://blog.jetbrains.com/kotlin/2026/07/introducing-the-kotlin-benchmark-for-ai-coding-agents) (JetBrains, Jul 2026) | Kotlin (not Android yet) | 105 SWE-bench-style Kotlin repo tasks; best ~86%. Android and KMP "planned" | Yes |
| [APPFORGE](https://proceedings.iclr.cc/paper_files/paper/2026/file/a421e88bb7db67cd0401475a0ed4a17d-Paper-Conference.pdf) (ICLR 2026) | Android | 101 tasks to generate a whole Android app | Yes |
| [AppEval](https://arxiv.org/pdf/2608.18588) | ArkTS, Swift, Kotlin | Mobile app repair | Not checked |
| [SwiftEval](https://arxiv.org/pdf/2505.24324) (MacPaw) | Swift | 28 hand-written Swift problems; SwiftUI category empty | Yes |
| [Flutter Evals](https://docs.flutter.dev/ai/evals) ([FlutterBench](https://docs.flutter.dev/ai/flutter-bench)) | Flutter | Official evals built on critical user journeys; dataset and rubrics at github.com/flutter/evals | Yes |
| [React Native Evals](https://callstack.com/blog/announcing-react-native-evals) (Callstack) | React Native | 43 evals (e.g. Reanimated, gesture handler); an LLM judge checks code against a requirements list | Yes |

## Benchmarks for agents that use a phone

| Name | What it measures | Open? |
| --- | --- | --- |
| [Mobile-Bench](https://aclanthology.org/2024.acl-long.478) (Xiaomi, ACL 2024) and [v2](https://arxiv.org/pdf/2505.11891v2) | 832 tasks incl. multi-app; CheckPoint metric | Yes |
| [MobileAgentBench](https://arxiv.org/html/2406.08184v1) | 100 tasks in 10 open-source apps | Yes |
| [AndroidWorld](https://arxiv.org/abs/2405.14573v5) (Google Research) | 116 tasks in 20 apps with programmatic success checks; nearing saturation (>90%) | Yes |
| [MobileWorld](https://arxiv.org/html/2512.19432v3) (ACL 2026) | 201 tasks in 20 apps, incl. agent-user interaction and MCP tasks | Yes |
| [iOSWorld](https://github.com/ljang0/iOSWorld) | 133 tasks in 26 SwiftUI apps on the iPhone Simulator; LLM judge | Yes |
| UINavBench (cited in [arXiv 2610.39264](https://arxiv.org/pdf/2610.39264)) | 116 tasks in 36 real iOS apps | Not checked |

## AI code review (products, not benchmarks)

Claude Code Review, CodeRabbit, GitHub Copilot code review and Qodo are widely deployed. One study of ~10,000 PRs found developers accepted about 36% of agent review comments ([summary](https://dev.to/rahulxsingh/the-state-of-ai-code-review-in-2026-trends-tools-and-whats-next-2gfh)). There is no mobile-specific public benchmark for them.

## General code-review benchmarks (not mobile)

- [SWE-PRBench](https://arxiv.org/html/2603.26130v1): 350 PRs with human ground truth; frontier models catch 15–31% of human-raised issues from the diff alone.
- c-CRAB: generates tests from human reviews to score agent reviews. AACR-Bench: multilingual, repository context. CR-Bench (Nutanix). ContextCRBench: 67,910 entries. Survey: [arXiv 2602.13377](https://arxiv.org/html/2602.13377).
- [ai-code-review-benchmark](https://github.com/Winding-Labs/ai-code-review-benchmark): open data on review tools for public PRs (F1, latency, cost per review).
- Closest mobile attempt: [mobile-pr-reviewer](https://github.com/saeedbashir/mobile-pr-reviewer) (Swift + RN). It ships its own eval harness; on unseen PRs none of its 8 findings were confirmed true.

## Testing, bug reproduction, accessibility

- Test generation (Android only, no shared benchmark, no XCUITest): [LELANTE](https://web3.arxiv.org/pdf/2504.20896), [VisiDroid](https://arxiv.org/html/2504.15917v1), [ScenGen](https://arxiv.org/html/2506.05079v3).
- Bug and crash reproduction from reports: ReBL, [TreeMind](https://arxiv.org/html/2509.22431v2), ReActDroid, CrashTranslator, LTGDroid. Each uses its own dataset.
- Accessibility detection: [ScreenAudit](https://arxiv.org/pdf/2504.02110), [TaskAudit](https://arxiv.org/html/2510.12972v1). A11y repair benchmark exists for web only (A11y-Bench).
- A 2026 survey ([arXiv 2606.15932](https://arxiv.org/pdf/2606.15932)) notes mobile benchmarks lack the code → render → interaction loop that web evaluation has.

## Where this benchmark fits

1. **Review, not repair.** Mobile benchmarks so far test agents that write or fix code, or agents that use a phone. None scores AI review of mobile pull requests, although review is where AI tools are most widely deployed.
2. **Every major framework, as separate packs.** Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native are scored separately, rather than as "Android" and "iOS".
3. **False alarms are measured, not just catches.** Clean pull requests with no known defect measure how often a reviewer raises noise, the most common complaint about AI reviewers.
4. **Real bugs with traceable answers.** Mined tasks come from fix commits in open-source apps, so every answer key points to the commit that proves it.

## Tools

- [Inspect AI](https://inspect.aisi.org.uk) — eval framework with sandboxed agent runs ([sandboxing](https://aisi.gov.uk/blog/the-inspect-sandboxing-toolkit-scalable-and-secure-ai-agent-evaluations)).
- [Android Accessibility Test Framework](https://developer.android.com/training/testing/espresso/accessibility-checking) and [XCUITest accessibility audits](https://developer.apple.com/videos/play/wwdc2023/10035/) — platform ground truth for on-device accessibility checks.
