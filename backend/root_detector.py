"""
root_detector.py — Root / capability tier detector.
Determines what recovery operations are available for a device.
"""

from typing import Optional

from adb_manager import ADBManager
from logger import get_logger

logger = get_logger()

TIER_DESCRIPTIONS = {
    1: (
        "Tier 1 — Basic Access: Your device is running Android 10 or below without root. "
        "We can scan publicly accessible storage areas (DCIM, Downloads, Documents, Music, "
        "Movies) and recover files that haven't been overwritten. "
        "Deep scan and deleted-file recovery are not available."
    ),
    2: (
        "Tier 2 — Enhanced Access: Your device runs Android 11+ without root. "
        "Scoped storage applies, so some app-private directories are inaccessible. "
        "We can recover files from shared storage and may use the companion agent "
        "for broader access. Deleted-file recovery is limited."
    ),
    3: (
        "Tier 3 — Full Access (Root): Root access is available. "
        "We can perform deep scans across the entire filesystem, recover deleted files "
        "from ext4/F2FS journals, and access all app-private data. "
        "Maximum recovery capability is enabled."
    ),
}


class RootDetector:
    """
    Detects root availability and assigns a capability tier to a device.

    Tier 1 — no root, Android < 11
    Tier 2 — no root, Android 11+
    Tier 3 — root available
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────

    async def check_root(self, serial: str) -> bool:
        """
        Return True if the device has a usable root shell.
        Runs `su -c id` and checks for 'uid=0'.
        """
        try:
            adb = await self._get_adb()
            output = await adb.run_shell(serial, "su -c id 2>/dev/null")
            has_root = "uid=0" in output
            logger.info(
                f"Root check for {serial}: {'rooted' if has_root else 'not rooted'}",
                module="RootDetector",
            )
            return has_root
        except Exception as exc:
            logger.warning(f"Root check failed for {serial}: {exc}", module="RootDetector")
            return False

    async def get_android_version(self, serial: str) -> str:
        """Return the Android version string (e.g. '13')."""
        try:
            adb = await self._get_adb()
            version = await adb.run_shell(
                serial, "getprop ro.build.version.release 2>/dev/null"
            )
            return version.strip() or "Unknown"
        except Exception as exc:
            logger.warning(
                f"Android version unavailable for {serial}: {exc}",
                module="RootDetector",
            )
            return "Unknown"

    async def get_capability_tier(self, serial: str) -> int:
        """
        Return the capability tier (1, 2, or 3) for a device.

        Tier 3 — root available
        Tier 2 — no root, Android 11+
        Tier 1 — no root, Android < 11
        """
        is_rooted = await self.check_root(serial)
        if is_rooted:
            return 3

        android_version = await self.get_android_version(serial)
        major = self._parse_major_version(android_version)

        if major >= 11:
            tier = 2
        else:
            tier = 1

        logger.info(
            f"Capability tier for {serial}: Tier {tier} "
            f"(Android {android_version}, root={is_rooted})",
            module="RootDetector",
        )
        return tier

    @staticmethod
    def get_tier_description(tier: int) -> str:
        """Return a user-friendly description for the given capability tier."""
        return TIER_DESCRIPTIONS.get(
            tier, f"Unknown tier {tier}. Please re-scan the device."
        )

    # ──────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────

    @staticmethod
    def _parse_major_version(version_str: str) -> int:
        """Parse the major integer version from a version string like '11.0.1'."""
        try:
            return int(version_str.split(".")[0])
        except (ValueError, IndexError):
            return 0
