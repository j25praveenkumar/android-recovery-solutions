"""
storage_engine.py — Storage analysis engine.
Provides storage info, directory tree, and file stats via ADB.
"""

import re
from dataclasses import dataclass, field
from typing import Optional

from adb_manager import ADBManager
from logger import get_logger

logger = get_logger()


@dataclass
class StorageInfo:
    """Aggregate storage statistics for a device."""

    total: int = 0          # bytes
    used: int = 0           # bytes
    free: int = 0           # bytes
    sd_card_present: bool = False
    sd_card_path: str = ""
    breakdown: dict[str, int] = field(default_factory=dict)  # category -> bytes


@dataclass
class FileStats:
    """Stats for a single remote file."""

    path: str = ""
    size: int = 0
    modified: str = ""
    permissions: str = ""
    owner: str = ""
    is_directory: bool = False
    exists: bool = False


class StorageEngine:
    """
    Analyses device storage via ADB shell commands.
    No third-party binaries are required beyond standard Android toolbox/toybox.
    """

    # Typical shared-storage category roots
    CATEGORY_PATHS: dict[str, list[str]] = {
        "Images":    ["/sdcard/DCIM", "/sdcard/Pictures"],
        "Videos":    ["/sdcard/Movies", "/sdcard/DCIM"],
        "Documents": ["/sdcard/Documents"],
        "Downloads": ["/sdcard/Download", "/sdcard/Downloads"],
        "Music":     ["/sdcard/Music", "/sdcard/Ringtones", "/sdcard/Podcasts"],
        "APKs":      ["/sdcard/Android/data"],
    }

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Storage overview
    # ──────────────────────────────────────────

    async def get_storage_info(self, serial: str) -> StorageInfo:
        """
        Return overall storage stats (total/used/free) plus a per-category
        size breakdown.
        """
        adb = await self._get_adb()
        info = StorageInfo()

        # Overall storage from df
        try:
            df_out = await adb.run_shell(serial, "df /sdcard 2>/dev/null | tail -n 1")
            parts = df_out.split()
            if len(parts) >= 4:
                info.total = int(parts[1]) * 1024
                info.used = int(parts[2]) * 1024
                info.free = int(parts[3]) * 1024
        except Exception as exc:
            logger.warning(f"df /sdcard failed for {serial}: {exc}", module="StorageEngine")

        # Category breakdown — du on key dirs
        for category, paths in self.CATEGORY_PATHS.items():
            total_cat = 0
            for path in paths:
                try:
                    du_out = await adb.run_shell(
                        serial, f"du -sk {path} 2>/dev/null | awk '{{print $1}}'"
                    )
                    val = du_out.strip()
                    if val.isdigit():
                        total_cat += int(val) * 1024
                except Exception:
                    pass
            if total_cat:
                info.breakdown[category] = total_cat

        # SD card
        sd_present, sd_path = await self.check_sd_card(serial)
        info.sd_card_present = sd_present
        info.sd_card_path = sd_path

        return info

    # ──────────────────────────────────────────
    # Directory tree
    # ──────────────────────────────────────────

    async def get_directory_tree(self, serial: str, path: str, depth: int = 2) -> dict:
        """
        Return a nested dict representing up to `depth` levels of a directory.
        Each node: {"name": str, "type": "dir"|"file", "size": int, "children": [...]}
        """
        adb = await self._get_adb()
        try:
            # List immediate children with type
            output = await adb.run_shell(
                serial,
                f"ls -la {path} 2>/dev/null",
            )
            return self._parse_ls_tree(serial, adb, path, output, depth)
        except Exception as exc:
            logger.warning(f"get_directory_tree({serial}, {path}) failed: {exc}",
                           module="StorageEngine")
            return {"name": path, "type": "dir", "children": [], "size": 0}

    def _parse_ls_tree(self, serial: str, adb: ADBManager,
                       path: str, ls_output: str, depth: int) -> dict:
        """Parse ls -la output into a tree dict (synchronous helper)."""
        children: list[dict] = []
        for line in ls_output.splitlines():
            parts = line.split()
            if len(parts) < 8:
                continue
            perm = parts[0]
            is_dir = perm.startswith("d")
            try:
                size = int(parts[4])
            except (ValueError, IndexError):
                size = 0
            name = parts[-1]
            if name in (".", ".."):
                continue
            node: dict = {
                "name": name,
                "path": f"{path.rstrip('/')}/{name}",
                "type": "dir" if is_dir else "file",
                "size": size,
            }
            children.append(node)
        return {"name": path, "type": "dir", "size": 0, "children": children}

    # ──────────────────────────────────────────
    # Accessible paths
    # ──────────────────────────────────────────

    async def list_accessible_paths(self, serial: str) -> list[str]:
        """
        Return a list of top-level paths that are readable without root.
        Tries each standard path and keeps those that respond without 'Permission denied'.
        """
        adb = await self._get_adb()
        candidates = [
            "/sdcard/DCIM",
            "/sdcard/Pictures",
            "/sdcard/Downloads",
            "/sdcard/Download",
            "/sdcard/Documents",
            "/sdcard/Music",
            "/sdcard/Movies",
            "/sdcard/Ringtones",
            "/sdcard/Podcasts",
            "/sdcard/Alarms",
            "/sdcard/Notifications",
            "/sdcard/.Trash",
            "/sdcard/Android/data",
        ]
        accessible: list[str] = []
        for p in candidates:
            try:
                out = await adb.run_shell(serial, f"ls {p} 2>&1 | head -1")
                if "Permission denied" not in out and "No such file" not in out:
                    accessible.append(p)
            except Exception:
                pass
        return accessible

    # ──────────────────────────────────────────
    # File stats
    # ──────────────────────────────────────────

    async def get_file_stats(self, serial: str, path: str) -> FileStats:
        """
        Return FileStats for a remote path using `adb shell stat`.
        """
        adb = await self._get_adb()
        stats = FileStats(path=path)
        try:
            # stat with a portable format
            output = await adb.run_shell(
                serial,
                f"stat -c '%n|%s|%y|%A|%U|%F' \"{path}\" 2>/dev/null",
            )
            if output:
                parts = output.strip().split("|")
                if len(parts) >= 6:
                    stats.size = int(parts[1]) if parts[1].isdigit() else 0
                    stats.modified = parts[2]
                    stats.permissions = parts[3]
                    stats.owner = parts[4]
                    stats.is_directory = "directory" in parts[5].lower()
                    stats.exists = True
        except Exception as exc:
            logger.warning(f"get_file_stats({serial}, {path}) failed: {exc}",
                           module="StorageEngine")
        return stats

    # ──────────────────────────────────────────
    # SD card detection
    # ──────────────────────────────────────────

    async def check_sd_card(self, serial: str) -> tuple[bool, str]:
        """
        Detect an external SD card.
        Returns (present: bool, mount_path: str).
        """
        adb = await self._get_adb()
        try:
            output = await adb.run_shell(
                serial,
                "cat /proc/mounts 2>/dev/null | grep -i 'vfat\\|exfat\\|sdcard1'",
            )
            for line in output.splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    mount = parts[1]
                    if "sdcard1" in mount or "extSdCard" in mount or "external_sd" in mount:
                        return True, mount
        except Exception as exc:
            logger.warning(f"check_sd_card({serial}) failed: {exc}", module="StorageEngine")
        return False, ""
