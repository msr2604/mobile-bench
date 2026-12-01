# Taxonomy

Every defect has one **bucket** (the task's `category`) and one to three **tags** from that bucket. Buckets are broad enough to report stable scores; tags are specific enough to explain misses, and most point to an outside standard.

A finding counts as a catch at the right file and line whatever bucket the reviewer chooses. Recall is reported per bucket, and bucket agreement (how often the reviewer's bucket matches the key) is reported separately.

The source of truth is [`review_bench/core/taxonomy.py`](../review_bench/core/taxonomy.py); the validator rejects unknown tags and tags from the wrong bucket.

## Why two levels

- **Few buckets** keep scores stable: at ~300 tasks over 6 frameworks, 8 buckets give ~6 tasks per framework and bucket. 50 buckets would give 1–2, which is noise.
- **Many tags** explain *why* a reviewer missed something, and tie each defect to an outside standard so the taxonomy is not just our opinion.

## Why these buckets

- What hurts users: crashes and broken features are the top app-store complaints; privacy problems hurt ratings most ([Khalid et al., IEEE Software 2014](https://swag.uwaterloo.ca/publications/what-do-mobile-app-users-complain-about.html)).
- What platforms punish: Google Play lowers visibility for apps over the crash, ANR and wake-lock thresholds ([Android vitals](https://developer.android.com/google/play/vitals)).
- Mobile-specific bug studies: lifecycle and concurrency errors ([Fan et al., ICSE 2018](https://arxiv.org/pdf/1801.07009)), device compatibility ([2024](https://arxiv.org/abs/2408.01810)), performance ([2024](https://arxiv.org/html/2407.05090v2)).
- Outside standards: [OWASP MASVS v2](https://cheatsheetseries.owasp.org/IndexMASVS.html) for security and privacy; WCAG 2.2 for accessibility.
- What developers value in review: comments that find real defects ([Bosu et al., Microsoft](https://www.microsoft.com/en-us/research/?p=168510)); the top complaint about AI reviewers is noise.

## Not scored

Style, naming, formatting and architecture or design-pattern opinions ("use MVVM here"). They have no checkable answer. A design problem that causes a bug is scored under the bucket of that bug (e.g. a ViewModel holding an Activity is `lifecycle_concurrency` / `lifecycle_leak`). Unscored comments count toward false positives.

Analytics is a tag (`correctness` / `analytics_event`), not a bucket: it is company-specific and rare.

## `correctness`

Logic errors, null handling, wrong behaviour, broken spec'd behaviour

| Tag | Reference |
| --- | --- |
| `logic_error` |  |
| `null_or_optional_handling` |  |
| `error_handling` |  |
| `wrong_state_update` |  |
| `navigation_bug` |  |
| `analytics_event` | spec'd analytics event dropped or renamed |

## `lifecycle_concurrency`

State lost on rotation or process death, main-thread blocking, races, work that outlives its screen

| Tag | Reference |
| --- | --- |
| `config_change_state_loss` | Android: configuration changes |
| `process_death_state_loss` | Android: saved state; iOS: state restoration |
| `lifecycle_leak` | observer, scope or callback outlives its screen |
| `main_thread_blocking` | Android vitals: ANR rate; iOS: hangs |
| `race_condition` |  |
| `ui_update_off_main_thread` |  |
| `background_execution_limits` | Android background limits; iOS background tasks |

## `performance_resources`

UI jank, slow startup, memory, battery and wake locks, app size

| Tag | Reference |
| --- | --- |
| `ui_jank` | excess recomposition / re-render, heavy work while drawing |
| `inefficient_list` | missing keys, no recycling, whole list re-rendered |
| `slow_startup` | Android vitals: startup; iOS: launch time |
| `memory` | leaks, large bitmaps, unbounded growth |
| `battery_wakelock` | Android vitals: excessive partial wake locks |
| `app_size` | large assets or dependencies |

## `network_offline_data`

Lost connection, timeouts and retries, caching, sync, database migrations, data loss

| Tag | Reference |
| --- | --- |
| `no_offline_handling` |  |
| `missing_timeout_or_retry` |  |
| `cache_bug` | stale, unbounded or wrongly keyed cache |
| `sync_conflict` |  |
| `db_migration` | missing or wrong schema migration |
| `data_loss` |  |

## `compatibility`

OS versions and API levels, screen sizes, dark mode, permission flows, missing hardware, store rules

| Tag | Reference |
| --- | --- |
| `os_version_api_level` | Android API level / iOS availability |
| `screen_size_orientation` | tablets, foldables, landscape |
| `dark_mode_theming` |  |
| `permission_flow` | runtime permission request and denial handling |
| `missing_hardware` | camera, sensors, telephony not present |
| `store_policy` | Google Play / App Store review rules |
| `oem_specific` | device maker quirks |

## `security_privacy`

OWASP MASVS: storage, crypto, auth, network, platform, code, resilience, privacy

| Tag | Reference |
| --- | --- |
| `insecure_storage` | MASVS-STORAGE |
| `weak_crypto` | MASVS-CRYPTO |
| `auth_session` | MASVS-AUTH |
| `insecure_network` | MASVS-NETWORK |
| `platform_interaction` | MASVS-PLATFORM: exported components, intents, deep links, WebViews |
| `hardcoded_secret` | MASVS-CODE |
| `tamper_resilience` | MASVS-RESILIENCE |
| `personal_data_exposure` | MASVS-PRIVACY: personal or health data in logs, analytics, crash reports |
| `privacy_consent_or_manifest` | MASVS-PRIVACY; Apple privacy manifest; Play data safety |

## `accessibility`

WCAG 2.2 and platform guidelines: labels, touch targets, text scaling, contrast, focus order

| Tag | Reference |
| --- | --- |
| `missing_label` | WCAG 1.1.1, 4.1.2 |
| `role_or_state_not_exposed` | WCAG 4.1.2 |
| `touch_target_size` | WCAG 2.5.8 |
| `text_scaling` | WCAG 1.4.4; Dynamic Type; Android font scale |
| `color_contrast` | WCAG 1.4.3, 1.4.11 |
| `focus_order` | WCAG 2.4.3 |
| `motion_animation` | WCAG 2.3.3; reduce motion |

## `localization`

Hard-coded strings, plurals, right-to-left layout, date and number formats

| Tag | Reference |
| --- | --- |
| `hardcoded_string` |  |
| `plurals` |  |
| `rtl_layout` |  |
| `date_number_format` |  |
| `string_concatenation` | sentences built from pieces cannot be translated |
| `text_expansion` | translated text clipped or truncated |
