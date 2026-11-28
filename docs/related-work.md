# Related work

Checked 28 Nov 2026. Numbers are from the linked pages; re-check before quoting.

## Benchmarks for agents that write mobile code

| Name | Platforms / frameworks | What it measures | Open? |
| --- | --- | --- | --- |
| [MobileDev-Bench](https://mobiledev-bench.github.io/) ([paper](https://arxiv.org/html/2603.24946)) | Android (Kotlin/Java), React Native, Flutter | ~400 real issue-resolution tasks from production apps; Docker harness. Frontier models resolve ~4%; fault localisation is the bottleneck; 0% on 6+ file changes | Yes, CC BY 4.0 |
| [Android Bench](https://developer.android.com/bench/methodology) (Google) | Android | v1: 100 real Android PRs (saturated near 90%). v2: 30 long-horizon agent tasks in containerised virtual devices, 5 runs per task, pass rate + completion rate | Method public; task availability unconfirmed |
| [SWE-Bench Mobile](https://arxiv.org/abs/2602.09540) | iOS (Swift/Objective-C) | Tasks from a production iOS codebase with PRDs and Figma designs; best configuration ~12% | Hosted only |

## Benchmarks for agents that use a phone

| Name | What it measures | Open? |
| --- | --- | --- |
| [Mobile-Bench](https://aclanthology.org/2024.acl-long.478) (Xiaomi, ACL 2024) and [v2](https://arxiv.org/pdf/2505.11891v2) | 832 tasks incl. multi-app; CheckPoint metric | Yes |
| [MobileAgentBench](https://arxiv.org/html/2406.08184v1) | 100 tasks in 10 open-source apps | Yes |
| [AndroidWorld](https://arxiv.org/abs/2405.14573v5) (Google Research) | 116 tasks in 20 apps with programmatic success checks | Yes |

## AI code review (products, not benchmarks)

Claude Code Review, CodeRabbit, GitHub Copilot code review and Qodo are widely deployed. One study of ~10,000 PRs found developers accepted about 36% of agent review comments ([summary](https://dev.to/rahulxsingh/the-state-of-ai-code-review-in-2026-trends-tools-and-whats-next-2gfh)). There is no mobile-specific public benchmark for them.

## Gaps these two benchmarks fill

1. **Review of mobile PRs** across frameworks: none found (Mobile Review Bench).
2. **Open native iOS implementation tasks**: SWE-Bench Mobile is hosted only (Mobile Implementation Bench).
3. **The same task on Android and iOS** for Flutter and React Native, to catch fixes that work on one platform and break the other (Mobile Implementation Bench).
4. **Compose and SwiftUI as first-class splits**, rather than "Android" and "iOS" as one bucket.

## Tools

- [Inspect AI](https://inspect.aisi.org.uk) — eval framework with sandboxed agent runs ([sandboxing](https://aisi.gov.uk/blog/the-inspect-sandboxing-toolkit-scalable-and-secure-ai-agent-evaluations)).
- [Android Accessibility Test Framework](https://developer.android.com/training/testing/espresso/accessibility-checking) and [XCUITest accessibility audits](https://developer.apple.com/videos/play/wwdc2023/10035/) — platform ground truth for on-device accessibility checks.
