"""Defect taxonomy: 8 buckets (recall per bucket and bucket agreement are reported) and tags (for analysis).

Each defect has one bucket (`category`) and 1-3 tags from that bucket.
Tags point to an outside standard where one exists, so the taxonomy is not just our opinion.
See docs/taxonomy.md for the reasoning.
"""

from __future__ import annotations

BUCKETS: dict[str, str] = {
    "correctness": "Logic errors, null handling, wrong behaviour, broken spec'd behaviour",
    "lifecycle_concurrency": "State lost on rotation or process death, main-thread blocking, races, work that outlives its screen",
    "performance_resources": "UI jank, slow startup, memory, battery and wake locks, app size",
    "network_offline_data": "Lost connection, timeouts and retries, caching, sync, database migrations, data loss",
    "compatibility": "OS versions and API levels, screen sizes, dark mode, permission flows, missing hardware, store rules",
    "security_privacy": "OWASP MASVS: storage, crypto, auth, network, platform, code, resilience, privacy",
    "accessibility": "WCAG 2.2 and platform guidelines: labels, touch targets, text scaling, contrast, focus order",
    "localization": "Hard-coded strings, plurals, right-to-left layout, date and number formats",
}

# tag -> (bucket, outside reference or "")
TAGS: dict[str, tuple[str, str]] = {
    # correctness
    "logic_error": ("correctness", ""),
    "null_or_optional_handling": ("correctness", ""),
    "error_handling": ("correctness", ""),
    "wrong_state_update": ("correctness", ""),
    "navigation_bug": ("correctness", ""),
    "analytics_event": ("correctness", "spec'd analytics event dropped or renamed"),
    # lifecycle_concurrency
    "config_change_state_loss": ("lifecycle_concurrency", "Android: configuration changes"),
    "process_death_state_loss": ("lifecycle_concurrency", "Android: saved state; iOS: state restoration"),
    "lifecycle_leak": ("lifecycle_concurrency", "observer, scope or callback outlives its screen"),
    "main_thread_blocking": ("lifecycle_concurrency", "Android vitals: ANR rate; iOS: hangs"),
    "race_condition": ("lifecycle_concurrency", ""),
    "ui_update_off_main_thread": ("lifecycle_concurrency", ""),
    "background_execution_limits": ("lifecycle_concurrency", "Android background limits; iOS background tasks"),
    # performance_resources
    "ui_jank": ("performance_resources", "excess recomposition / re-render, heavy work while drawing"),
    "inefficient_list": ("performance_resources", "missing keys, no recycling, whole list re-rendered"),
    "slow_startup": ("performance_resources", "Android vitals: startup; iOS: launch time"),
    "memory": ("performance_resources", "leaks, large bitmaps, unbounded growth"),
    "battery_wakelock": ("performance_resources", "Android vitals: excessive partial wake locks"),
    "app_size": ("performance_resources", "large assets or dependencies"),
    # network_offline_data
    "no_offline_handling": ("network_offline_data", ""),
    "missing_timeout_or_retry": ("network_offline_data", ""),
    "cache_bug": ("network_offline_data", "stale, unbounded or wrongly keyed cache"),
    "sync_conflict": ("network_offline_data", ""),
    "db_migration": ("network_offline_data", "missing or wrong schema migration"),
    "data_loss": ("network_offline_data", ""),
    # compatibility
    "os_version_api_level": ("compatibility", "Android API level / iOS availability"),
    "screen_size_orientation": ("compatibility", "tablets, foldables, landscape"),
    "dark_mode_theming": ("compatibility", ""),
    "permission_flow": ("compatibility", "runtime permission request and denial handling"),
    "missing_hardware": ("compatibility", "camera, sensors, telephony not present"),
    "store_policy": ("compatibility", "Google Play / App Store review rules"),
    "oem_specific": ("compatibility", "device maker quirks"),
    # security_privacy (OWASP MASVS v2)
    "insecure_storage": ("security_privacy", "MASVS-STORAGE"),
    "weak_crypto": ("security_privacy", "MASVS-CRYPTO"),
    "auth_session": ("security_privacy", "MASVS-AUTH"),
    "insecure_network": ("security_privacy", "MASVS-NETWORK"),
    "platform_interaction": ("security_privacy", "MASVS-PLATFORM: exported components, intents, deep links, WebViews"),
    "hardcoded_secret": ("security_privacy", "MASVS-CODE"),
    "tamper_resilience": ("security_privacy", "MASVS-RESILIENCE"),
    "personal_data_exposure": ("security_privacy", "MASVS-PRIVACY: personal or health data in logs, analytics, crash reports"),
    "privacy_consent_or_manifest": ("security_privacy", "MASVS-PRIVACY; Apple privacy manifest; Play data safety"),
    # accessibility (WCAG 2.2)
    "missing_label": ("accessibility", "WCAG 1.1.1, 4.1.2"),
    "role_or_state_not_exposed": ("accessibility", "WCAG 4.1.2"),
    "touch_target_size": ("accessibility", "WCAG 2.5.8"),
    "text_scaling": ("accessibility", "WCAG 1.4.4; Dynamic Type; Android font scale"),
    "color_contrast": ("accessibility", "WCAG 1.4.3, 1.4.11"),
    "focus_order": ("accessibility", "WCAG 2.4.3"),
    "motion_animation": ("accessibility", "WCAG 2.3.3; reduce motion"),
    # localization
    "hardcoded_string": ("localization", ""),
    "plurals": ("localization", ""),
    "rtl_layout": ("localization", ""),
    "date_number_format": ("localization", ""),
    "string_concatenation": ("localization", "sentences built from pieces cannot be translated"),
    "text_expansion": ("localization", "translated text clipped or truncated"),
}

assert all(bucket in BUCKETS for bucket, _ in TAGS.values())


def tags_for(bucket: str) -> list[str]:
    return [tag for tag, (b, _) in TAGS.items() if b == bucket]
