# Related work

Last reviewed 15 December 2026. Numbers are from the linked pages; re-check before quoting.

## Benchmarks for agents that write mobile code

| Name | Platforms / frameworks | What it measures | Open? |
| --- | --- | --- | --- |
| [MobileDev-Bench](https://mobiledev-bench.github.io/) ([paper](https://arxiv.org/abs/2603.24946)) | Android (Kotlin/Java), React Native, Flutter | 407 real issue-resolution tasks from 19 production apps. Four models resolve 3–4% end to end, and under 6% when told which files to change | Yes |
| [Android Bench](https://developer.android.com/bench) (Google, [v2 method](https://developer.android.com/bench/methodology/2)) | Android | v1: 100 real Android PRs. v2 (Sep 2026): 30 long tasks (new apps, migrations, features); best pass rate about 40% | v1 is [on GitHub](https://github.com/android-bench/android-bench); v2 tasks are private |
| [SWE-Bench Mobile](https://arxiv.org/abs/2602.09540) | iOS (Swift/Objective-C) | 50 tasks from one production iOS codebase, with product specs and Figma designs; best configuration 12% | Hosted only |
| [Kotlin Benchmark](https://kotlinlang.org/benchmark/methodology/) (JetBrains) | Kotlin, including Android and Kotlin Multiplatform | 100 engineering tasks; 30 of the 70 open ones are Android and 10 are Multiplatform | 70 open, 30 private |
| [APPFORGE](https://proceedings.iclr.cc/paper_files/paper/2026/file/a421e88bb7db67cd0401475a0ed4a17d-Paper-Conference.pdf) (ICLR 2026) | Android | 101 tasks to generate a whole Android app | Yes |
| [AppEval](https://arxiv.org/abs/2608.18588) (Aug 2026) | Android; iOS and HarmonyOS planned | 200 audited Android repair tasks checked on the installed app; five agents pass 22–90% on the first try. iOS and HarmonyOS results are not published yet | Not checked |
| [SwiftEval](https://arxiv.org/pdf/2505.24324) (MacPaw) | Swift | 28 hand-written Swift problems; SwiftUI category empty | Yes |
| [Flutter Evals](https://docs.flutter.dev/ai/evals) ([FlutterBench](https://docs.flutter.dev/ai/flutter-bench)) | Flutter | Official evaluation framework at github.com/flutter/evals; the FlutterBench page says "coming soon" | Framework only |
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

## AI code review

Covered by Review Bench; see [its related work](https://github.com/msr2604/mobile-bench/blob/main/review-bench/docs/related-work.md).

## Testing, bug reproduction, accessibility

- Test generation (Android only, no shared benchmark, no XCUITest): [LELANTE](https://arxiv.org/abs/2504.20896), [VisiDroid](https://arxiv.org/html/2504.15917v1), [ScenGen](https://arxiv.org/html/2506.05079v3).
- Bug and crash reproduction from reports: ReBL, [TreeMind](https://arxiv.org/html/2509.22431v2), ReActDroid, CrashTranslator, LTGDroid. Each uses its own dataset.
- Accessibility detection: [ScreenAudit](https://arxiv.org/pdf/2504.02110), [TaskAudit](https://arxiv.org/html/2510.12972v1). A11y repair benchmark exists for web only (A11y-Bench).
- A 2026 survey ([arXiv 2606.15932](https://arxiv.org/pdf/2606.15932)) notes mobile benchmarks lack the code → render → interaction loop that web evaluation has.

## Gaps this benchmark aims to fill

None is filled yet: Implementation Bench has no real tasks so far.

1. **Open iOS tasks from real apps, checked by tests.** SWE-Bench Mobile is hosted only, and AppEval's iOS results are not published yet. Android is already well covered.
2. **The same task on Android and iOS** for Flutter and React Native, to catch fixes that work on one platform and break the other.
3. **Compose and SwiftUI as first-class splits**, rather than "Android" and "iOS" as one bucket.
4. **On-device checks of AI-written code** (accessibility, jank, app size, startup, permissions and privacy manifests): no benchmark found.

Other gaps seen but out of scope here: mobile UI test writing (Espresso/XCUITest/Maestro), mobile design-to-code, open migration tasks (Views to Compose, UIKit to SwiftUI).

## Tools

- [Inspect AI](https://inspect.aisi.org.uk) — eval framework with sandboxed agent runs ([sandboxing](https://aisi.gov.uk/blog/the-inspect-sandboxing-toolkit-scalable-and-secure-ai-agent-evaluations)).
- [Android Accessibility Test Framework](https://developer.android.com/training/testing/espresso/accessibility-checking) and [XCUITest accessibility audits](https://developer.apple.com/videos/play/wwdc2023/10035/) — platform ground truth for on-device accessibility checks.
