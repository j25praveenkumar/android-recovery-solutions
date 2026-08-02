"""
scanner.py — Quick scan (Tier 1/2) and Deep scan (Tier 3) engines.
Android-compatible: uses find + stat (no -printf, not supported by toybox).
Covers ALL accessible internal storage paths, not just /sdcard.
"""

import asyncio
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Callable, Awaitable, Optional

from adb_manager import ADBManager
from classifier import FileClassifier
from logger import get_logger

logger = get_logger()

# ─────────────────────────────────────────────────────────────────────────────
# EVERY possible path accessible without root on Android devices
# Covers: standard Android, Samsung, Xiaomi, OPPO/Realme, OnePlus, Vivo, Huawei
# Internal storage on Android is mounted at /storage/emulated/0
# /sdcard is just a symlink to /storage/emulated/0 on modern Android
# ─────────────────────────────────────────────────────────────────────────────
ALL_SCAN_PATHS = [
    # ── Internal storage roots (both symlink and real path) ──────────────────
    "/storage/emulated/0",          # Real internal storage path (Android 5+)
    "/sdcard",                      # Symlink to /storage/emulated/0

    # ── Camera & Photos ──────────────────────────────────────────────────────
    "/storage/emulated/0/DCIM",
    "/storage/emulated/0/DCIM/Camera",
    "/storage/emulated/0/DCIM/Screenshots",
    "/storage/emulated/0/Pictures",
    "/storage/emulated/0/Pictures/Screenshots",
    "/storage/emulated/0/Screenshots",

    # ── Downloads ────────────────────────────────────────────────────────────
    "/storage/emulated/0/Download",
    "/storage/emulated/0/Downloads",

    # ── Documents ────────────────────────────────────────────────────────────
    "/storage/emulated/0/Documents",
    "/storage/emulated/0/Document",

    # ── Media ────────────────────────────────────────────────────────────────
    "/storage/emulated/0/Music",
    "/storage/emulated/0/Movies",
    "/storage/emulated/0/Video",
    "/storage/emulated/0/Videos",
    "/storage/emulated/0/Ringtones",
    "/storage/emulated/0/Alarms",
    "/storage/emulated/0/Notifications",
    "/storage/emulated/0/Podcasts",
    "/storage/emulated/0/Audiobooks",
    "/storage/emulated/0/Record",          # Call recordings
    "/storage/emulated/0/Recordings",

    # ── WhatsApp ─────────────────────────────────────────────────────────────
    "/storage/emulated/0/WhatsApp/Media",
    "/storage/emulated/0/WhatsApp/Databases",
    "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media",
    "/storage/emulated/0/Android/media/com.whatsapp.w4b/WhatsApp Business/Media",

    # ── Telegram ─────────────────────────────────────────────────────────────
    "/storage/emulated/0/Telegram",
    "/storage/emulated/0/Android/media/org.telegram.messenger",
    "/storage/emulated/0/Android/media/org.telegram.plus",

    # ── Instagram / Facebook / Snapchat ──────────────────────────────────────
    "/storage/emulated/0/Pictures/Instagram",
    "/storage/emulated/0/Pictures/Facebook",
    "/storage/emulated/0/DCIM/Instagram",
    "/storage/emulated/0/Android/media/com.instagram.android",
    "/storage/emulated/0/Android/media/com.snapchat.android",

    # ── Social media general ─────────────────────────────────────────────────
    "/storage/emulated/0/Android/media/com.facebook.katana",
    "/storage/emulated/0/Android/media/com.twitter.android",
    "/storage/emulated/0/Android/media/com.tiktok.android",
    "/storage/emulated/0/Android/media/com.zhiliaoapp.musically",  # TikTok alt

    # ── Backup folders ───────────────────────────────────────────────────────
    "/storage/emulated/0/Backup",
    "/storage/emulated/0/backup",
    "/storage/emulated/0/Backups",

    # ── Samsung specific ─────────────────────────────────────────────────────
    "/storage/emulated/0/DCIM/Camera",
    "/storage/emulated/0/DCIM/Burst",
    "/storage/emulated/0/DCIM/SlowMotion",
    "/storage/emulated/0/DCIM/FastMotion",
    "/storage/emulated/0/Samsung",
    "/storage/emulated/0/SmartSwitch",

    # ── Xiaomi / MIUI specific ───────────────────────────────────────────────
    "/storage/emulated/0/MIUI",
    "/storage/emulated/0/MIUI/backup",
    "/storage/emulated/0/MIUI/Gallery",
    "/storage/emulated/0/Xiaomi",
    "/storage/emulated/0/DCIM/MIUI",

    # ── OPPO / Realme / OnePlus ──────────────────────────────────────────────
    "/storage/emulated/0/ColorOS",
    "/storage/emulated/0/OPPO",
    "/storage/emulated/0/Realme",
    "/storage/emulated/0/OnePlus",

    # ── Huawei ───────────────────────────────────────────────────────────────
    "/storage/emulated/0/HuaweiBackup",
    "/storage/emulated/0/HiSuite",
    "/storage/emulated/0/EMUI",

    # ── Vivo ─────────────────────────────────────────────────────────────────
    "/storage/emulated/0/VivoBackup",

    # ── Trash / Recycle bin (RECOVERABLE — deleted files) ───────────────────
    "/storage/emulated/0/.Trash",
    "/storage/emulated/0/.trash",
    "/storage/emulated/0/.Trashes",
    "/storage/emulated/0/.recently_deleted",
    "/storage/emulated/0/.trashed",

    # ── Android media (accessible without root on Android 11+) ───────────────
    "/storage/emulated/0/Android/media",

    # ── Misc common folders ──────────────────────────────────────────────────
    "/storage/emulated/0/Bluetooth",
    "/storage/emulated/0/Books",
    "/storage/emulated/0/ebooks",
    "/storage/emulated/0/AdobeReader",
    "/storage/emulated/0/Zedge",
    "/storage/emulated/0/SHAREit",
    "/storage/emulated/0/Xender",
    "/storage/emulated/0/UC Downloads",

    # ── External SD card (if present) ────────────────────────────────────────
    "/storage/sdcard1",
    "/storage/extSdCard",
    "/storage/external_sd",
    "/mnt/sdcard",
    "/mnt/extSdCard",
]

# Paths that contain RECOVERABLE (deleted/trashed) files
RECOVERABLE_PATH_MARKERS = {
    "/.Trash", "/.trash", "/.Trashes", "/.recently_deleted", "/.trashed",
    "/.trashed-", "/Recently Deleted",
}

# Filename patterns that indicate a file is in trash / pending delete
RECOVERABLE_NAME_MARKERS = {
    ".trashed-", ".deleted-", ".trash-",
}

def _is_recoverable(path: str, name: str) -> bool:
    """Return True if this file is deleted/trashed (recoverable), False if present."""
    path_lower = path.lower()
    name_lower = name.lower()
    for marker in RECOVERABLE_PATH_MARKERS:
        if marker.lower() in path_lower:
            return True
    for marker in RECOVERABLE_NAME_MARKERS:
        if name_lower.startswith(marker.lower()):
            return True
    return False

# Per-scan file limit — prevents UI freeze with huge results
MAX_FILES_PER_SCAN = 5000

ProgressCallback = Callable[[int, int, str], Awaitable[None]]


@dataclass
class ScannedFile:
    """Represents a file discovered during a scan."""
    path: str
    name: str
    size: int
    modified_time: str
    extension: str
    category: str
    file_status: str = "present"     # "present" | "recoverable"
    session_id: int = 0
    device_serial: str = ""

    def to_dict(self) -> dict:
        return {
            "path": self.path, "name": self.name, "size": self.size,
            "modified_time": self.modified_time, "extension": self.extension,
            "category": self.category, "file_status": self.file_status,
            "session_id": self.session_id, "device_serial": self.device_serial,
        }


class QuickScanner:
    """
    Scans all accessible storage paths on Android without root.
    Uses find + stat — Android toybox compatible.
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None
        self._classifier = FileClassifier()
        self._cancelled = False

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    def cancel(self) -> None:
        self._cancelled = True

    async def scan(
        self,
        serial: str,
        session_id: int,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> list[ScannedFile]:
        """
        Full accessible storage scan.
        Checks which paths exist first, then scans each one.
        Deduplicates files by path across overlapping directories.
        Limits total to MAX_FILES_PER_SCAN to prevent UI freeze.
        """
        self._cancelled = False
        adb = await self._get_adb()
        all_files: list[ScannedFile] = []
        seen_paths: set[str] = set()

        # Find which paths actually exist on this device
        accessible = await self._check_paths(adb, serial, ALL_SCAN_PATHS)
        logger.info(
            f"QuickScan: {len(accessible)} accessible paths on {serial}",
            module="QuickScanner",
        )

        total = len(accessible)

        for idx, base_path in enumerate(accessible):
            if self._cancelled:
                break
            if len(all_files) >= MAX_FILES_PER_SCAN:
                logger.info(
                    f"QuickScan: hit {MAX_FILES_PER_SCAN} file limit, stopping",
                    module="QuickScanner",
                )
                break

            if progress_callback:
                await progress_callback(idx, total, base_path)

            try:
                remaining = MAX_FILES_PER_SCAN - len(all_files)
                lines = await self._find_files(adb, serial, base_path, limit=remaining)
                files = self._parse_lines(lines, serial, session_id, seen_paths)
                all_files.extend(files)
                if files:
                    logger.info(
                        f"  {base_path}: {len(files)} files", module="QuickScanner"
                    )
            except Exception as exc:
                logger.warning(
                    f"QuickScan error on {base_path}: {exc}", module="QuickScanner"
                )

        if progress_callback:
            await progress_callback(total, total, "done")

        logger.info(
            f"QuickScan complete — {len(all_files)} files total", module="QuickScanner"
        )
        return all_files

    # ─────────────────────────────────────────────────────────────────────────
    # Android-compatible find command
    # ─────────────────────────────────────────────────────────────────────────

    async def _find_files(
        self,
        adb: ADBManager,
        serial: str,
        base_path: str,
        max_depth: int = 6,
        limit: int = 1000,
    ) -> list[str]:
        """
        Find all regular files under base_path.
        Returns lines in format: path|size|mtime

        Android toybox find does NOT support -printf.
        Strategy: find -type f, then xargs stat -c "%n|%s|%y"
        Fallback: just return paths with size=0 if stat fails.
        """
        # Method 1: find + stat (best - gives size and time)
        cmd = (
            f'find "{base_path}" -maxdepth {max_depth} -type f 2>/dev/null'
            f' | head -n {limit}'
            f' | tr "\\n" "\\0"'
            f' | xargs -0 stat -c "%n|%s|%y" 2>/dev/null'
        )
        output = await adb.run_shell(serial, cmd)

        if output and "|" in output:
            return [ln for ln in output.splitlines() if "|" in ln and ln.strip()]

        # Method 2: find only — paths without size (still useful)
        cmd2 = (
            f'find "{base_path}" -maxdepth {max_depth} -type f 2>/dev/null'
            f' | head -n {limit}'
        )
        output2 = await adb.run_shell(serial, cmd2)
        if output2:
            result = []
            for p in output2.splitlines():
                p = p.strip()
                if p:
                    result.append(f"{p}|0|")
            return result

        return []

    async def _check_paths(
        self, adb: ADBManager, serial: str, candidates: list[str]
    ) -> list[str]:
        """
        Check which paths exist and are readable on the device.
        Uses a single batched shell call for speed.
        """
        # Build one-liner: for each path, echo if it's a readable directory
        script_parts = []
        for p in candidates:
            script_parts.append(f'[ -d "{p}" ] && [ -r "{p}" ] && echo "OK:{p}"')
        script = " ; ".join(script_parts)

        output = await adb.run_shell(serial, f'sh -c \'{script}\' 2>/dev/null')

        accessible = []
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("OK:"):
                accessible.append(line[3:])

        # Fallback: individual checks if batch failed
        if not accessible:
            logger.info(
                "Batch path check failed, using individual checks", module="QuickScanner"
            )
            for path in candidates:
                out = await adb.run_shell(serial, f'ls "{path}" 2>&1 | head -1')
                out = out.strip()
                if out and "No such file" not in out and "Permission denied" not in out and "not found" not in out.lower():
                    accessible.append(path)

        # Remove duplicates (since /sdcard and /storage/emulated/0 are the same)
        seen: set[str] = set()
        deduped = []
        for p in accessible:
            if p not in seen:
                seen.add(p)
                deduped.append(p)

        return deduped

    def _parse_lines(
        self,
        lines: list[str],
        serial: str,
        session_id: int,
        seen_paths: set[str],
    ) -> list[ScannedFile]:
        """Parse find+stat output into ScannedFile objects. Deduplicates globally."""
        files: list[ScannedFile] = []
        for line in lines:
            line = line.strip()
            if not line:
                continue

            parts = line.split("|", 2)
            path = parts[0].strip()
            if not path or path in seen_paths:
                continue

            # Normalize path: treat /sdcard/X and /storage/emulated/0/X as same
            norm = path.replace("/sdcard/", "/storage/emulated/0/")
            if norm in seen_paths:
                continue

            seen_paths.add(path)
            seen_paths.add(norm)

            # Size
            size = 0
            if len(parts) > 1:
                s = parts[1].strip()
                if s.isdigit():
                    size = int(s)

            # Modified time
            modified = parts[2].strip() if len(parts) > 2 else ""

            posix = PurePosixPath(path)
            name = posix.name
            if not name or name.startswith(".") and len(name) <= 1:
                continue

            extension = posix.suffix.lower().lstrip(".")
            category = self._classifier.classify_by_extension(name)
            status = "recoverable" if _is_recoverable(path, name) else "present"

            files.append(ScannedFile(
                path=path,
                name=name,
                size=size,
                modified_time=modified,
                extension=extension,
                category=category,
                file_status=status,
                session_id=session_id,
                device_serial=serial,
            ))
        return files


class DeepScanner:
    """
    Deep scan engine — requires root (Tier 3).
    Scans /data, /system areas inaccessible without root.
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None
        self._classifier = FileClassifier()
        self._cancelled = False

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    def cancel(self) -> None:
        self._cancelled = True

    async def deep_scan(
        self,
        serial: str,
        session_id: int,
        progress_callback: Optional[ProgressCallback] = None,
        is_rooted: bool = False,
    ) -> list[ScannedFile]:
        """Full filesystem scan with root access."""
        if not is_rooted:
            raise PermissionError(
                "Deep scan requires root access (Tier 3). "
                "This device does not have root available."
            )

        self._cancelled = False
        adb = await self._get_adb()
        all_files: list[ScannedFile] = []
        seen_paths: set[str] = set()

        # Paths only accessible with root
        root_paths = [
            "/data/media/0",           # Internal storage (root mirror)
            "/data/data",              # App private data
            "/data/user/0",            # User-specific app data
            "/data/user_de/0",         # Device-encrypted app data
            "/data/misc",              # Misc system data
            "/storage/emulated/0",     # Full shared storage
        ]
        total = len(root_paths)

        for idx, base_path in enumerate(root_paths):
            if self._cancelled:
                break
            if progress_callback:
                await progress_callback(idx, total, base_path)

            try:
                cmd = (
                    f'su -c \'find "{base_path}" -maxdepth 10 -type f 2>/dev/null'
                    f' | head -n 2000'
                    f' | tr "\\n" "\\0"'
                    f' | xargs -0 stat -c "%n|%s|%y" 2>/dev/null\''
                )
                output = await adb.run_shell(serial, cmd)
                lines = [ln for ln in output.splitlines() if ln.strip()]
                files = self._parse_lines(lines, serial, session_id, seen_paths)
                all_files.extend(files)
                logger.info(
                    f"DeepScan {base_path}: {len(files)} files", module="DeepScanner"
                )
            except Exception as exc:
                logger.error(
                    f"DeepScan error on {base_path}: {exc}", module="DeepScanner"
                )

        if progress_callback:
            await progress_callback(total, total, "done")

        logger.info(
            f"DeepScan complete — {len(all_files)} files", module="DeepScanner"
        )
        return all_files

    def _parse_lines(
        self, lines: list[str], serial: str, session_id: int, seen_paths: set[str]
    ) -> list[ScannedFile]:
        files: list[ScannedFile] = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|", 2)
            path = parts[0].strip()
            if not path or path in seen_paths:
                continue
            seen_paths.add(path)
            size = 0
            if len(parts) > 1 and parts[1].strip().isdigit():
                size = int(parts[1].strip())
            modified = parts[2].strip() if len(parts) > 2 else ""
            posix = PurePosixPath(path)
            name = posix.name
            if not name:
                continue
            extension = posix.suffix.lower().lstrip(".")
            category = FileClassifier().classify_by_extension(name)
            files.append(ScannedFile(
                path=path, name=name, size=size, modified_time=modified,
                extension=extension, category=category,
                session_id=session_id, device_serial=serial,
            ))
        return files
