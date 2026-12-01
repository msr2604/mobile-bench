# Candidate source repos

Open-source apps to mine tasks from. Licence, main language, stars and last push read from the GitHub API on 28 Nov 2026. "Tests?" and "Builds cleanly?" are still to check per repo.

| Framework | Repo | Licence | Main language | Stars | Last push | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| compose | [android/nowinandroid](https://github.com/android/nowinandroid) | Apache-2.0 | Kotlin | 22.1k | 2026-11-28 | Google's reference Compose app; strong tests |
| compose / android_views | [wikimedia/apps-android-wikipedia](https://github.com/wikimedia/apps-android-wikipedia) | Apache-2.0 | Kotlin | 3.1k | 2026-11-26 | Mixed Views + Compose |
| compose / android_views | [Automattic/pocket-casts-android](https://github.com/Automattic/pocket-casts-android) | MPL-2.0 | Kotlin | 2.9k | 2026-11-27 | Large production app |
| swiftui / uikit | [wikimedia/wikipedia-ios](https://github.com/wikimedia/wikipedia-ios) | MIT | Swift | 3.5k | 2026-11-28 | Mostly UIKit |
| uikit / swiftui | [mozilla-mobile/firefox-ios](https://github.com/mozilla-mobile/firefox-ios) | MPL-2.0 | Swift | 13.1k | 2026-11-28 | Large, active, many tests |
| swiftui / uikit | [Automattic/pocket-casts-ios](https://github.com/Automattic/pocket-casts-ios) | MPL-2.0 | Swift | 1.8k | 2026-11-27 | Pairs with the Android app |
| swiftui | [Dimillian/IceCubesApp](https://github.com/Dimillian/IceCubesApp) | AGPL-3.0 | Swift | 7.1k | 2026-10-13 | Modern SwiftUI Mastodon client |
| flutter | [immich-app/immich](https://github.com/immich-app/immich) | AGPL-3.0 | TypeScript (repo) | 120.3k | 2026-11-28 | Flutter app lives in `mobile/` of a monorepo |
| flutter | [AppFlowy-IO/AppFlowy](https://github.com/AppFlowy-IO/AppFlowy) | AGPL-3.0 | Dart | 79.7k | 2026-11-15 | Desktop + mobile Flutter |
| react_native | [bluesky-social/social-app](https://github.com/bluesky-social/social-app) | MIT | TypeScript | 18.4k | 2026-11-28 | Expo / React Native |
| react_native | [Expensify/App](https://github.com/Expensify/App) | MIT | TypeScript | 5.1k | 2026-11-28 | Very active, large |
| react_native | [mattermost/mattermost-mobile](https://github.com/mattermost/mattermost-mobile) | Apache-2.0 | TypeScript | 2.8k | 2026-11-28 | Mature RN app |

Still needed: a second Flutter app with good tests, and an Android Views-heavy app.

## Licence notes

- Tasks store diffs (small code excerpts) plus repo and commit references, not whole repos.
- Keep each task's `source.license`. AGPL and MPL repos need their licence and attribution kept with any excerpt; check with someone who knows licensing before the public release.
