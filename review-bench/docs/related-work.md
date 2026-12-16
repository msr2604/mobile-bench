# Related work

How Review Bench relates to other benchmarks and tools. Last reviewed 15 December 2026; figures come from the linked pages and change often, so check the sources before quoting them.

## Benchmarks for AI code review

General benchmarks, not built for mobile. The last two columns are the ones this project cares about most.

| Name | Size and ground truth | Clean pull requests | Mobile |
| --- | --- | --- | --- |
| [GitHub ReviewBench](https://github.com/review-bench/ReviewBench) (2026) | 219 PRs; findings mostly proposed by AI reviewers, then checked by people | Not a design goal | At least 3 mobile-app PRs (Android, Flutter, React Native) |
| [CRBugBench](https://arxiv.org/abs/2610.13668) (Oct 2026) | 1,000 open-source and 800 private tasks; human-verified bugs traced to the PR that introduced them. The best agent finds 71.9% in its first five comments | None found | Not reported |
| [SWR-Bench](https://arxiv.org/abs/2509.01494) (2025, updated 2026) | 1,000 manually verified Python PRs | **500** | No |
| [Qodo PR-Review-Bench](https://huggingface.co/datasets/Qodo/PR-Review-Bench) (2026) | 100 PRs with planted defects | No | 13 PRs from Firefox for iOS |
| [MacroscopeBench](https://macroscope.com/content/ai-code-review-benchmark-best-models) (2026) | Over 12,000 bugs traced to fix commits, 14 languages; no dataset link found | Yes, number not stated | Not stated |
| [Macroscope 2025](https://macroscope.com/blog/code-review-benchmark) | 118 bugs from fix commits; Swift and Kotlin among 8 languages | No | Not stated |
| [CR-Bench-v2](https://arxiv.org/abs/2611.02566) (Nov 2026) | 584 tasks from SWE-bench defects, 174 of them verified | No; measures how useful comments are | No |
| [SWE-PRBench](https://arxiv.org/abs/2603.26130) (2026) | 350 PRs with human review comments; models catch 15–31% of them from the diff alone | None found | Not reported |
| [c-CRAB](https://arxiv.org/abs/2603.23448) (2026) | 184 PRs; human review comments turned into tests | No | Not reported |
| [AACR-Bench](https://arxiv.org/abs/2601.19494) (2026) | 200 PRs, 10 languages; human and AI comments checked by engineers | None found | No |
| [Martian](https://github.com/withmartian/code-review-benchmark) | 50 PRs with human comments, plus a [large online set](https://arxiv.org/abs/2611.26942) scored by what developers acted on | No | Not reported |

Also: [ContextCRBench](https://arxiv.org/abs/2511.07017) (67,910 entries), [FineCR](https://arxiv.org/abs/2612.01019) (Python), [Winding-Labs](https://github.com/Winding-Labs/ai-code-review-benchmark) (open scores for review tools) and a [survey](https://arxiv.org/abs/2602.13377).

A small mobile project, [mobile-pr-reviewer](https://github.com/saeedbashir/mobile-pr-reviewer) (Swift and React Native), is a review tool that ships its own evaluation. On recent PRs from 15 apps it had not seen, it posted 7 findings: 1 real bug, 5 plausible and 1 false alarm.

## Studies of AI code review in use

- [CodeRabbit on 10,191 PRs](https://arxiv.org/abs/2607.03316): developers accepted 36.4% of its comments and rejected 56.3%.
- [AI-written Android and iOS PRs](https://arxiv.org/abs/2602.12144): 2,901 PRs, studied for whether they were accepted, not how they were reviewed.
- We found no study of how AI reviewers do on mobile pull requests.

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

## Testing, bug reproduction, accessibility

- Test generation (Android only, no shared benchmark, no XCUITest): [LELANTE](https://arxiv.org/abs/2504.20896), [VisiDroid](https://arxiv.org/html/2504.15917v1), [ScenGen](https://arxiv.org/html/2506.05079v3).
- Bug and crash reproduction from reports: ReBL, [TreeMind](https://arxiv.org/html/2509.22431v2), ReActDroid, CrashTranslator, LTGDroid. Each uses its own dataset.
- Accessibility detection: [ScreenAudit](https://arxiv.org/pdf/2504.02110), [TaskAudit](https://arxiv.org/html/2510.12972v1). A11y repair benchmark exists for web only (A11y-Bench).
- A 2026 survey ([arXiv 2606.15932](https://arxiv.org/pdf/2606.15932)) notes mobile benchmarks lack the code → render → interaction loop that web evaluation has.

## Where this benchmark fits

Several parts of Review Bench have been done before. Tracing bugs to their fix commits is also how CRBugBench and Macroscope work, and SWR-Bench scored reviewers on clean pull requests first, with more of them and with people checking each one. General benchmarks also include some mobile pull requests.

We found no other public benchmark with these:

1. **Dedicated to mobile review.** Every task is a change to a mobile app.
2. **Every major framework as a separate pack.** Jetpack Compose, Android Views, SwiftUI, UIKit, Flutter and React Native are scored separately.
3. **One score for catching bugs and staying quiet.** The review score combines bugs found with the share of clean pull requests left alone.
4. **Decoys.** Some clean pull requests contain code that looks wrong but is correct.

"Found" means in an English-language search of public sources in December 2026. If you know of one we missed, please open an issue.

**Names.** Review Bench is not related to GitHub's ReviewBench, and Mobile Bench is not related to Xiaomi's Mobile-Bench, which tests agents that use a phone.

## Tools

- [Inspect AI](https://inspect.aisi.org.uk) — eval framework with sandboxed agent runs ([sandboxing](https://aisi.gov.uk/blog/the-inspect-sandboxing-toolkit-scalable-and-secure-ai-agent-evaluations)).
- [Android Accessibility Test Framework](https://developer.android.com/training/testing/espresso/accessibility-checking) and [XCUITest accessibility audits](https://developer.apple.com/videos/play/wwdc2023/10035/) — platform ground truth for on-device accessibility checks.
