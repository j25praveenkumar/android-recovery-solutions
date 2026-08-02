<div align="center">

# 📱 Android Recovery Solutions

### Offline Intelligent Android Recovery & Storage Analyzer

**100% Offline · Privacy First · No Cloud · No Data Leaves Your PC**

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/python-3.11-green)
![Node](https://img.shields.io/badge/node-18%2B-green)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-orange)

</div>

---

## What Is This?

**Android Recovery Solutions** is a desktop application that connects to your Android phone via USB and helps you:

- **Scan** all accessible storage folders on the device
- **Browse** every file currently on the phone — photos, videos, documents, audio, APKs
- **Identify** deleted or trashed files that can still be recovered
- **Recover** selected files to your PC with SHA-256 integrity verification
- **Analyze** storage health — duplicates, junk files, large files, category breakdown
- **Generate** full session reports

Everything runs **100% locally**. No internet connection needed. No data is sent anywhere. No accounts, no subscriptions.

---

## How It Works

```
Your Android Phone
       │
   USB Cable (ADB)
       │
  ┌────▼──────────────────────────────────────────────┐
  │         Android Recovery Solutions                 │
  │                                                    │
  │  Python Backend (FastAPI :8765)                    │
  │    ├─ Device Detection Engine                      │
  │    ├─ Storage Scanner (60+ folder paths)           │
  │    ├─ File Classifier (magic bytes + extension)    │
  │    ├─ Intelligent Analysis Engine (rule-based)     │
  │    ├─ Recovery Engine (adb pull + SHA-256 verify)  │
  │    └─ SQLite Database                              │
  │                                                    │
  │  React Frontend (Vite + Electron)                  │
  │    ├─ Devices Page                                 │
  │    ├─ Scan Page                                    │
  │    ├─ Files Page  (Present / Recoverable split)    │
  │    ├─ Analysis Page                                │
  │    ├─ Recovery Page                                │
  │    ├─ Reports Page                                 │
  │    └─ Settings Page                                │
  └────────────────────────────────────────────────────┘
       │
  Recovered files saved to your PC folder
```

---

## Recovery Tiers

The app is honest about what it can and cannot do based on your device:

| Tier | Requirements | What You Get |
|------|-------------|--------------|
| **Tier 1 — Basic** | Any Android, no root | Scan DCIM, Downloads, Documents, Music, Movies, Trash |
| **Tier 2 — Enhanced** | Android 11+, no root | Everything above + WhatsApp, Telegram, app media folders |
| **Tier 3 — Full** | Root access (Magisk) | Full filesystem, /data/data, deleted file recovery from journal |

> ⚠️ Modern Android encryption and TRIM mean truly deleted files from internal storage **cannot be recovered without root**. The app clearly shows you which tier is active before every scan.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Desktop UI | Electron 31 |
| Frontend | React 18 · TypeScript · Vite · Tailwind CSS |
| State | Zustand |
| Charts | Recharts |
| Backend | Python 3.11 · FastAPI · uvicorn |
| ADB | adbutils 2.7 |
| Database | SQLite (aiosqlite) |
| Images | Pillow |
| Video | OpenCV (headless) |
| Transport | REST + WebSocket (localhost only) |

---

## Project Structure

```
Android Recovery Solutions/
│
├── backend/                    Python FastAPI backend
│   ├── api_server.py           Main entry point — REST + WebSocket server
│   ├── adb_manager.py          ADB device manager (singleton)
│   ├── device_engine.py        Device detection + info
│   ├── root_detector.py        Tier 1/2/3 capability detection
│   ├── scanner.py              Quick scan + Deep scan engines
│   ├── classifier.py           File type detection (magic bytes)
│   ├── analysis_engine.py      Offline rule-based intelligence engine
│   ├── metadata.py             EXIF + file metadata extraction
│   ├── preview.py              Thumbnail generation
│   ├── recovery.py             adb pull + SHA-256 verification
│   ├── verifier.py             File integrity checker
│   ├── report.py               Report generator
│   ├── companion_agent.py      Companion APK manager (Tier 2)
│   ├── database.py             SQLite async DB + repository pattern
│   ├── logger.py               Singleton logger
│   ├── storage_engine.py       Storage stats via ADB
│   └── requirements.txt        Python dependencies
│
├── frontend/                   React + Electron frontend
│   ├── src/
│   │   ├── App.tsx             Root component + WebSocket setup
│   │   ├── components/         All page components
│   │   │   ├── DevicesPage.tsx
│   │   │   ├── ScanPage.tsx
│   │   │   ├── FilesPage.tsx   Present + Recoverable split view
│   │   │   ├── AnalysisPage.tsx
│   │   │   ├── RecoveryPage.tsx
│   │   │   ├── ReportsPage.tsx
│   │   │   └── SettingsPage.tsx
│   │   ├── store/appStore.ts   Zustand global state
│   │   ├── api/client.ts       Axios API client + TypeScript types
│   │   └── hooks/useWebSocket.ts  WebSocket hook
│   ├── electron/
│   │   ├── main.ts             Electron main process
│   │   └── preload.ts          Context bridge
│   └── package.json
│
├── companion-agent-apk/        Android helper APK (Phase 2)
├── start-backend.bat           Start Python backend
├── start-frontend.bat          Start React dev server
├── start-all.bat               Start both at once
├── start-electron.bat          Start desktop (Electron) mode
└── README.md
```

---

# Complete Setup Guide

Follow every step in order. Do not skip.

---

## Step 1 — Install Prerequisites

### 1.1 Python 3.11

1. Go to **https://www.python.org/downloads/release/python-3119/**
2. Download **Windows installer (64-bit)**
3. Run the installer
4. ✅ **Check "Add Python to PATH"** at the bottom of the installer — this is critical
5. Click **Install Now**
6. Verify in a new terminal:
   ```cmd
   py -3.11 --version
   ```
   Expected output: `Python 3.11.x`

---

### 1.2 Node.js

1. Go to **https://nodejs.org/**
2. Download the **LTS version** (18.x or higher)
3. Run the installer — keep all defaults, make sure **"Add to PATH"** is checked
4. Verify:
   ```cmd
   node --version
   npm --version
   ```
   Expected: `v18.x.x` or higher for node, `9.x.x` or higher for npm

---

### 1.3 ADB (Android Debug Bridge)

ADB is the tool that communicates with your Android phone.

1. Go to **https://developer.android.com/tools/releases/platform-tools**
2. Click **"Download SDK Platform-Tools for Windows"**
3. Extract the ZIP (e.g. to `C:\platform-tools\`)
4. Add it to your system PATH:
   - Press `Win + S` → search **"Environment Variables"**
   - Click **"Environment Variables..."**
   - Under **System variables**, find **Path** → click **Edit**
   - Click **New** → type `C:\platform-tools`
   - Click OK on all dialogs
5. Open a **new** terminal and verify:
   ```cmd
   adb --version
   ```
   Expected: `Android Debug Bridge version 1.0.xx`

---

## Step 2 — Prepare Your Android Phone

### 2.1 Enable Developer Options

1. Open **Settings** on your phone
2. Go to **About phone**
3. Find **Build number**
4. **Tap "Build number" 7 times** rapidly
5. You'll see: *"You are now a developer!"*

---

### 2.2 Enable USB Debugging

1. Go back to **Settings**
2. You'll now see **Developer options** (usually at the bottom of Settings, or under System → Developer options)
3. Open **Developer options**
4. Find **USB debugging** and **turn it ON**
5. Confirm the warning dialog

---

### 2.3 Connect Your Phone to PC

1. Plug in your phone via USB cable
2. On your phone, you'll see a popup: **"Allow USB debugging?"**
3. Tap **"Always allow from this computer"**
4. Tap **Allow**
5. Verify connection on your PC:
   ```cmd
   adb devices
   ```
   Expected output:
   ```
   List of devices attached
   XXXXXXXXXX    device
   ```
   If it shows `unauthorized` — unlock your phone and check for the popup again.
   If it shows nothing — try a different USB cable (some cables are charge-only).

---

## Step 3 — Download the Project

### Option A — Clone with Git
```cmd
git clone https://github.com/YOUR_USERNAME/android-recovery-solutions.git
cd "android-recovery-solutions"
```

### Option B — Download ZIP
1. Click **Code → Download ZIP** on GitHub
2. Extract to a folder, e.g. `C:\recoveryproj\Android Recovery Solutions\`
3. Open a terminal in that folder

---

## Step 4 — Install Backend Dependencies

Open a terminal and run:

```cmd
cd backend
py -3.11 -m pip install -r requirements.txt
```

This installs:
- `fastapi` + `uvicorn` — web server
- `adbutils` — ADB device communication
- `Pillow` — image thumbnail generation
- `opencv-python-headless` — video thumbnail generation
- `aiosqlite` — async SQLite database
- `websockets` — real-time progress streaming
- `pydantic` — request/response validation

Expected last line: `Successfully installed ...`

---

## Step 5 — Install Frontend Dependencies

```cmd
cd frontend
npm install
```

This installs React, Electron, Tailwind CSS, and all UI libraries.

Expected last line: `added XXX packages`

---

## Step 6 — Run the Application

You have three options:

---

### Option A — Easiest: Run Both at Once

Double-click **`start-all.bat`** in the project root.

This opens two terminal windows:
- **Backend** on `http://127.0.0.1:8765`
- **Frontend** on `http://localhost:5173`

Then open your browser and go to: **http://localhost:5173**

---

### Option B — Manual (two separate terminals)

**Terminal 1 — Backend:**
```cmd
cd backend
py -3.11 api_server.py
```
You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://127.0.0.1:8765
```

**Terminal 2 — Frontend:**
```cmd
cd frontend
npm run dev
```
You should see:
```
  VITE v5.x.x  ready in XXX ms
  ➜  Local:   http://localhost:5173/
```

Then open **http://localhost:5173** in your browser.

---

### Option C — Desktop App (Electron)

Double-click **`start-electron.bat`**

This launches the full desktop application window (no browser needed).

---

## Step 7 — Using the App

### 7.1 Detect Your Device

1. Go to the **Devices** tab
2. Click **"Scan for Devices"**
3. Your phone should appear with model, battery, storage info and tier badge

If it shows **"Unknown"** for model — run `adb devices` in a terminal to confirm the device is connected.

---

### 7.2 Run a Scan

1. Go to the **Scan** tab
2. You'll see your device's capability tier (Tier 1, 2, or 3)
3. Select **Quick Scan** (works on all devices, no root needed)
4. Click **Start Quick Scan**
5. Wait for it to complete — progress shows in real time

The scan covers 60+ folder paths:
- DCIM, Camera, Screenshots, Pictures
- Downloads, Documents
- Music, Movies, Videos, Recordings
- WhatsApp, Telegram, Instagram media
- Backup folders, Trash/Recycle bin
- Samsung, Xiaomi, OPPO, Huawei specific folders

---

### 7.3 Browse Files

Go to the **Files** tab. Files are split into two sections:

| Tab | What It Shows |
|-----|--------------|
| **🔴 Recoverable Files** | Deleted/trashed files — these can be recovered |
| **📁 Present Files** | Files currently on your device — backup or recover |

Use the category filter pills (Images, Videos, Documents, etc.) to narrow down.
Use the search box to find specific files by name or path.
Scroll down to load more — it loads 100 rows at a time to stay fast.

---

### 7.4 Recover Files

1. In the **Files** tab, check the files you want
2. Click **"Recover X files"** (top right)
3. Or go to the **Recovery** tab directly
4. Set your **destination folder** (e.g. `C:\Users\YourName\Desktop\Recovered`)
5. Click **Recover**
6. Each file is verified with SHA-256 after transfer

---

### 7.5 View Analysis

Go to the **Analysis** tab to see:
- Storage health score (0–100)
- Duplicate files wasting space
- Junk/temp file sizes
- File breakdown by category (pie chart)
- Personalized recommendations

---

### 7.6 Export a Report

Go to the **Reports** tab → click **Load Report** → click **Export JSON**

---

## Troubleshooting

### "No devices found" after clicking Scan for Devices

| Check | Fix |
|-------|-----|
| ADB not installed | Install Platform Tools, add to PATH |
| USB debugging off | Enable in Developer Options |
| Phone locked | Unlock phone, check for popup |
| Wrong USB cable | Use a data cable, not charge-only |
| ADB daemon not running | Run `adb kill-server` then `adb start-server` |

---

### Device shows "Unknown" model and 0 B storage

Run this in a terminal:
```cmd
adb shell getprop ro.product.model
adb shell df /storage/emulated/0
```
If these work, restart the backend. If not, the USB connection is the issue.

---

### Backend fails to start

```cmd
cd backend
py -3.11 -m pip install -r requirements.txt --force-reinstall
py -3.11 api_server.py
```

---

### Frontend won't open / blank page

```cmd
cd frontend
npm install
npm run dev
```
Make sure the backend is running first — the frontend needs it for the health check.

---

### Port 8765 already in use

The backend auto-finds a free port if 8765 is taken. Check the terminal output for the actual port, e.g.:
```
Starting server on http://127.0.0.1:8766
```
Then update `frontend/src/api/client.ts` line 3 to match.

---

### Scan finds 0 files

1. Make sure phone is unlocked during scan
2. Run `adb shell ls /storage/emulated/0` — if it returns files, the scanner will find them
3. Some phones need the USB mode set to **File Transfer (MTP)** — check your phone's notification bar after connecting

---

## FAQ

**Q: Does this work on Mac/Linux?**
The backend (Python) works on all platforms. The `.bat` startup scripts are Windows-only. On Mac/Linux, run the backend and frontend manually (Steps 6B above).

**Q: Will it delete anything from my phone?**
No. The app is read-only — it only reads and copies files. It never deletes or modifies anything on the device.

**Q: Why does Deep Scan require root?**
Android's security model prevents any app (including ADB) from reading `/data/data` or recovering truly deleted blocks without root. This is a fundamental Android limitation, not a limitation of this app.

**Q: Is my data safe?**
Yes. Everything runs locally on your PC. No data is sent to any server. No internet connection is used at any point.

**Q: The app found 10,000+ files. Is that normal?**
Yes — a typical phone has thousands of files in accessible storage. Use the category filters and search to find what you need.

---

## Version Roadmap

| Version | Status | Features |
|---------|--------|----------|
| **v1.0** | ✅ Current | Tier 1/2 scan · Offline analysis · File recovery · Reports |
| **v2.0** | 🔜 Planned | Tier 3 root carving · ML recovery prediction · Wireless ADB |
| **v3.0** | 🔜 Planned | Local LLM guidance · Windows raw drive recovery · Multi-device |

---

## Contributing

Pull requests are welcome. For major changes, open an issue first.

1. Fork the repo
2. Create a branch: `git checkout -b feature/your-feature`
3. Commit: `git commit -m "add: your feature"`
4. Push: `git push origin feature/your-feature`
5. Open a Pull Request

---

## License

MIT — see [LICENSE](LICENSE) file.

---

<div align="center">

Built with Python · React · Electron · ADB

**No cloud. No tracking. Your data stays on your machine.**

</div>
