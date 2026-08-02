# Companion Agent APK

This folder holds the companion recovery agent APK (`recovery-agent.apk`).

## What it does
The companion agent is a minimal Android app that:
- Requests `MANAGE_EXTERNAL_STORAGE` permission (Android 11+)
- Enables the backend to access scoped-storage-restricted directories
- Required only for **Tier 2** operation on Android 11+

## Status
**v1.0.0 — Stub placeholder.**
The APK source is in scope for Version 1 Phase 5 (see blueprint section 11).
Without it, Tier 1 (Android ≤10) scans work fully.
On Android 11+ without the APK, accessible shared-storage paths still scan fine.

## Building (future)
Source will be a minimal Android Studio project targeting API 30+:
- Package name: `com.androidrecovery.agent`
- Permissions: `READ_EXTERNAL_STORAGE`, `WRITE_EXTERNAL_STORAGE`, `MANAGE_EXTERNAL_STORAGE`
- No UI required — background service only
