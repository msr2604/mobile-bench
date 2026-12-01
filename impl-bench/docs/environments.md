# Build and test environments

Most of the effort in this benchmark goes into making each task build and test the same way every time.

| Platform | Machine | Notes |
| --- | --- | --- |
| `android` | Linux or macOS with a JDK and the Android SDK | JVM unit tests through the project's Gradle wrapper; no emulator needed |
| `ios` | macOS with Xcode and a simulator runtime | XCTest through `xcodebuild`; GitHub-hosted macOS runners or a self-hosted Mac |
| `host` | Any machine with the tool | Jest, `flutter test`, Node tests |

`environments/toolchains.toml` lists what each toolchain needs on the path; `impl-bench doctor` shows what this machine has. Pin versions in each task's setup command from the source repository's own CI configuration (Gradle wrapper, `.xcode-version`, `.fvmrc`, `.nvmrc`).

## Reproducibility

1. Pin toolchain versions per task.
2. Warm dependency caches at the base commit (Gradle, CocoaPods, pub, `node_modules`) so a run does not depend on the network.
3. Run each task's tests three times at the real change before accepting it (`impl-bench verify` does this).
4. Unit tests first; instrumented and UI tests later.
5. Container images for Android builds are planned for 0.4.
