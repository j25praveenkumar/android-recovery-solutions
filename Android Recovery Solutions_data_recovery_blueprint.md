# Android Recovery Solutions — Offline Intelligent Android Recovery & Storage Analyzer
### Complete Development Blueprint (v3 — Final)

## Objective
Build a professional, **100% offline** Android data recovery application that detects Android devices, scans accessible storage, classifies files, estimates recovery probability, previews recoverable content, and recovers selected files to a PC — with an honest split between what's recoverable without root and what requires root/physical access, plus a rule-based intelligence layer for insights (no cloud, no external AI APIs).

**Core Principles:** Privacy First · 100% Offline · No Cloud Dependency · Local Processing · Transparent Recovery Analysis

---

## 1. Recommended Technology Stack

**Frontend**
- React + Electron (desktop UI)
- Tailwind CSS

**Backend**
- Python 3.11+
- ADB (Android Debug Bridge)
- Local FastAPI server (Python) exposed to Electron over REST + WebSocket

**Companion Android Agent**
- Minimal APK, installed via ADB, requests `MANAGE_EXTERNAL_STORAGE` / SAF access
- Required on Android 11+ to read beyond scoped-storage limits

**Database**
- SQLite

**Libraries**
- `adbutils` — device/session management
- `Pillow`, `opencv-python` — thumbnail/preview generation
- `hashlib` — SHA-256 integrity checks + duplicate detection
- `asyncio` — batched ADB shell operations
- `logging` — structured logs
- `pytsk3` — root-mode / raw image analysis only (not available for stock non-root devices)
- `fastapi`, `uvicorn`, `websockets` — backend server + live progress streaming

**Windows-side recovery (separate module, if in scope)**
- `pytsk3` or wrapped `TestDisk`/`PhotoRec` binary for NTFS/FAT raw sector recovery
- Requires admin rights (`\\.\PhysicalDriveN` access)
- Kept as an independent engine, not bolted onto the Android pipeline

**AI Strategy**
- No local LLM in v1. Rule-based Intelligent Analysis Engine only — fully offline, deterministic, no model weights to ship.

---

## 2. Overall System Architecture

```
Android Device
   ↓
ADB Connection ── (Android 11+) → Companion Agent APK (storage access)
   ↓
Device Detection Engine
   ↓
Storage Analyzer  →  Root Check (root vs non-root branch)
   ↓                        ↓
Accessible-File Scan   Raw Block / Image Scan (root or SD-card-on-PC only)
   ↓                        ↓
        File System Analyzer
   ↓
Quick Scan  /  Deep Scan (trash & app-cache carving, non-root)
   ↓
Metadata Extraction
   ↓
File Classification
   ↓
Integrity Verification (SHA-256)
   ↓
Intelligent Analysis Engine (recovery probability, duplicates, storage health)
   ↓
Preview Generation
   ↓
Recovery Scheduler
   ↓
Recovery Engine (adb pull)
   ↓
Verification & Report
```

The root-check branch determines which scan strategy is possible; the Intelligent Analysis Engine sits right after verification so every recovered/scanned file carries a confidence score before it reaches the UI.

---

## 3. Recovery Capability Tiers

| Tier | What it does | Requirements | Realistic outcome |
|---|---|---|---|
| **Tier 1 — Accessible Recovery** | Pulls files still present: Google Photos/Files trash, `.trashed-*` files, DCIM thumbnails, app caches | Plain ADB, no root | Works today, on any device |
| **Tier 2 — Companion Agent Recovery** | Uses installed helper APK to access scoped-storage-restricted folders | ADB install + user grants `MANAGE_EXTERNAL_STORAGE` | Works on Android 11+ without root |
| **Tier 3 — Deep/Carved Recovery** | Raw block reading + file signature carving on unallocated space | Root required, or SD card mounted directly on PC | Only possible on rooted devices or removable SD cards — not stock internal storage |

This tier should be shown to the user in-app before a scan starts, so expectations are set correctly.

---

## 4. Development Modules

1. Device Detection Engine
2. Root/Capability Detector
3. Companion Agent Manager
4. Storage Analyzer
5. File System Analyzer
6. Quick Scan Engine (Tier 1)
7. Deep Scan Engine (Tier 3, root-gated)
8. Metadata Engine
9. Classification Engine
10. **Intelligent Analysis Engine** — recovery probability scoring, duplicate detection, storage health, corruption detection
11. Preview Engine
12. Recovery Engine
13. Verification Engine
14. Reporting Engine
15. Settings & Logs
16. Backend API Layer (FastAPI + WebSocket bridge to Electron)

---

## 5. Algorithms

**Quick Scan (Tier 1)**
- Batch `adb shell find` + `stat` calls (not per-file round trips)
- Traverse trash/cache directories + accessible folders
- Time Complexity: O(n)

**Deep Scan / File Carving (Tier 3 — root or SD-card-on-PC only)**
- Read raw blocks from device image or mounted SD card
- Compare against file signature database, reconstruct files
- Not available on stock non-root internal storage — gate this in code, not just docs

**Integrity Check**
- Validate file headers against expected signature
- Compare declared size vs actual size
- Generate SHA-256 hash (also used for duplicate detection)

**Recovery Probability Scoring**

Applies to **Tier 1/2 files** (still-existing/trashed files), where all four signals are actually knowable offline:

| Signal | Points |
|---|---|
| Valid file header | +40 |
| Valid file size | +20 |
| Metadata available | +20 |
| Not flagged as overwritten/truncated | +20 |

| Score | Rating |
|---|---|
| 90–100 | Excellent |
| 70–89 | Good |
| 40–69 | Partial |
| 0–39 | Poor |

For **Tier 3 carved files**, "not overwritten" can't be verified without raw block comparison — use a separate, lower-confidence heuristic based on signature-match completeness and reconstructed-block contiguity instead of the four-signal score above. Label Tier 3 results as "estimated" in the UI, not scored the same way as Tier 1/2.

**Recovery**
- Queue selected files
- Copy using `adb pull` (Tier 1/2) or direct file copy (Tier 3, mounted SD card)
- Verify copied file against pre-recovery hash

---

## 6. Intelligent Analysis Engine — Detail

Fully offline, rule-based — no LLM, no internet, no external API calls.

**Functions:**
- Recovery probability estimation (see scoring above)
- Storage health analysis (usage breakdown, junk files, large files)
- Duplicate file detection (via SHA-256 hash comparison)
- File categorization (by type/signature)
- Corruption detection (header/size mismatch)
- Recovery recommendations (which files to prioritize recovering first)

**Storage Intelligence Dashboard should surface:**
- Storage usage breakdown
- Junk files
- Large files
- Duplicate files
- File categories
- Estimated recovery success per file/category

---

## 7. Supported File Types
- **Images:** JPG, PNG, GIF, BMP, HEIC
- **Videos:** MP4, AVI, MKV
- **Documents:** PDF, DOCX, XLSX, PPTX
- **Audio:** MP3, WAV
- **Archives:** ZIP, RAR
- **APK files**

---

## 8. Database Design

Tables:
- `devices`
- `scan_sessions`
- `files` (includes recovery-probability score, tier, duplicate-hash reference)
- `recovery_history`
- `capability_tier` — records whether a session ran as Tier 1/2/3, for accurate reporting
- `analysis_results` — stores Intelligent Analysis Engine output per file/session
- `settings`
- `logs`

---

## 9. Communication Layer

Electron (Node) and the Python backend need a defined transport:

- Run Python backend as a local **FastAPI** server (`localhost` only, random port)
- Electron talks to it over:
  - **REST** for one-shot commands (start scan, pull file, get device list)
  - **WebSocket** for live progress streaming (scan %, files found, recovery queue status) — this is what the Observer pattern plugs into
- Avoid raw subprocess + stdout parsing — fragile at scale, breaks the progress-update design

---

## 10. Recommended Folder Structure

```
Android Recovery Solutions/
 frontend/
 backend/
   api_server.py            (FastAPI + WebSocket)
   adb_manager.py
   device_engine.py
   root_detector.py
   companion_agent.py
   storage_engine.py
   scanner.py
   metadata.py
   classifier.py
   analysis_engine.py       (Intelligent Analysis Engine)
   preview.py
   recovery.py
   verifier.py
   report.py
 companion-agent-apk/        (minimal Android helper app source)
 database/
 docs/
```

---

## 11. Development Phases

1. ADB integration and device detection
2. Root/capability detection + tier routing
3. Storage information
4. File scanning (Tier 1: trash/cache scan)
5. Companion agent APK (Tier 2, Android 11+ access)
6. Search and filtering
7. Intelligent Analysis Engine (recovery scoring, duplicates, storage health)
8. Preview
9. Recovery
10. Reporting
11. UI polishing (show capability tier + confidence scores clearly)
12. Root-mode / carving research (Tier 3, optional, advanced)

---

## 12. Professional Design Patterns
- **Factory** — Device/session creation
- **Strategy** — Quick vs Deep Scan, Tier 1/2/3 routing, scoring method per tier
- **Observer** — Progress updates (via WebSocket)
- **Repository** — Database access layer
- **Singleton** — Logger
- **Queue** — Recovery tasks

---

## 13. Limitations
- Modern Android security, scoped storage, encryption, and flash-memory TRIM mean deleted internal-storage files usually cannot be recovered without root.
- True file carving (Tier 3) needs root access or a physically removable SD card mounted on the PC — not possible over plain ADB on a stock, non-rooted device.
- Recovery probability scores are estimates based on available signals, not guarantees — this should be stated in the UI wherever a score is shown.
- The app must clearly show the user, before each scan: which tier is running and what kind of results to expect.

---

## 14. Version Roadmap

**Version 1**
- 100% offline, non-root Tier 1/2 recovery
- Rule-based Intelligent Analysis Engine (no AI model, no internet)
- Companion agent for Android 11+ scoped storage

**Version 2**
- Tier 3 root-mode carving support
- Machine learning model for recovery prediction, trained on historical recovery data (still offline/local)
- Wireless ADB, duplicate detection UI, PDF recovery reports

**Version 3**
- Optional local LLM for natural-language explanations, troubleshooting, and recovery guidance — runs fully offline, no cloud calls
- Windows-side raw drive recovery module (separate engine, `PhysicalDriveN` access, admin-only)
- Multi-device support, cloud backup (opt-in, clearly separate from the offline-first core)

---

## 15. Product Positioning
**Android Recovery Solutions — Offline Intelligent Android Recovery & Storage Analyzer**

Not just a recovery tool — a privacy-first, fully local recovery and storage intelligence app. No cloud dependency, no data leaves the device/PC, transparent about what tier of recovery was actually performed and how confident each result is.
