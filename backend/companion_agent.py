"""
companion_agent.py — Companion APK manager.
Handles install, permission requests, and path discovery via the recovery agent APK.
"""

from pathlib import Path
from typing import Optional

from adb_manager import ADBManager
from logger import get_logger

logger = get_logger()

APK_PATH = str(Path(__file__).parent / "companion-agent-apk" / "recovery-agent.apk")
PACKAGE_NAME = "com.androidrecovery.agent"

# Paths that the companion agent can unlock
AGENT_ACCESSIBLE_PATHS = [
    "/sdcard/Android/data",
    "/sdcard/Android/obb",
    "/data/media/0",
    "/sdcard/.Trash",
    "/sdcard/.trashed",
]


class CompanionAgentManager:
    """
    Manages the companion recovery agent APK.
    The agent extends accessible paths on non-rooted Android 11+ devices (Tier 2).
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Installation state
    # ──────────────────────────────────────────

    async def is_installed(self, serial: str) -> bool:
        """
        Check if the companion agent is installed on the device.
        Uses `pm list packages` to search for the package name.
        """
        try:
            adb = await self._get_adb()
            output = await adb.run_shell(
                serial, f"pm list packages 2>/dev/null | grep {PACKAGE_NAME}"
            )
            installed = PACKAGE_NAME in output
            logger.info(
                f"Companion agent {'found' if installed else 'not found'} on {serial}",
                module="CompanionAgent",
            )
            return installed
        except Exception as exc:
            logger.error(
                f"is_installed check failed for {serial}: {exc}", module="CompanionAgent"
            )
            return False

    async def install(self, serial: str) -> bool:
        """
        Install the companion agent APK on the device.
        Returns True on success.
        """
        apk = Path(APK_PATH)
        if not apk.exists():
            logger.error(
                f"Companion APK not found at {APK_PATH}", module="CompanionAgent"
            )
            return False

        try:
            adb = await self._get_adb()
            success = await adb.install_apk(serial, APK_PATH)
            if success:
                logger.info(
                    f"Companion agent installed on {serial}", module="CompanionAgent"
                )
            else:
                logger.warning(
                    f"Companion agent installation failed on {serial}",
                    module="CompanionAgent",
                )
            return success
        except Exception as exc:
            logger.error(
                f"install failed for {serial}: {exc}", module="CompanionAgent"
            )
            return False

    async def request_permissions(self, serial: str) -> bool:
        """
        Grant required permissions to the companion agent via adb shell pm grant.
        Returns True if all permissions were granted.
        """
        permissions = [
            "android.permission.READ_EXTERNAL_STORAGE",
            "android.permission.WRITE_EXTERNAL_STORAGE",
            "android.permission.MANAGE_EXTERNAL_STORAGE",
        ]
        adb = await self._get_adb()
        all_granted = True
        for perm in permissions:
            try:
                output = await adb.run_shell(
                    serial,
                    f"pm grant {PACKAGE_NAME} {perm} 2>&1",
                )
                if "Exception" in output or "not installed" in output:
                    logger.warning(
                        f"Permission {perm} could not be granted: {output}",
                        module="CompanionAgent",
                    )
                    all_granted = False
                else:
                    logger.info(
                        f"Granted {perm} to companion agent on {serial}",
                        module="CompanionAgent",
                    )
            except Exception as exc:
                logger.error(
                    f"request_permissions error ({perm}): {exc}", module="CompanionAgent"
                )
                all_granted = False
        return all_granted

    async def is_active(self, serial: str) -> bool:
        """
        Check if the companion agent process is currently running.
        Uses `pidof` or `ps` to check for the package.
        """
        try:
            adb = await self._get_adb()
            output = await adb.run_shell(
                serial,
                f"pidof {PACKAGE_NAME} 2>/dev/null || "
                f"ps -A 2>/dev/null | grep {PACKAGE_NAME}",
            )
            return bool(output.strip())
        except Exception as exc:
            logger.warning(
                f"is_active check failed for {serial}: {exc}", module="CompanionAgent"
            )
            return False

    async def get_accessible_paths(self, serial: str) -> list[str]:
        """
        Return the list of filesystem paths unlocked by the companion agent.
        Only returns paths that the agent is confirmed installed for.
        """
        if not await self.is_installed(serial):
            logger.info(
                f"Companion agent not installed on {serial} — returning empty path list",
                module="CompanionAgent",
            )
            return []

        adb = await self._get_adb()
        accessible: list[str] = []
        for path in AGENT_ACCESSIBLE_PATHS:
            try:
                out = await adb.run_shell(
                    serial,
                    f"run-as {PACKAGE_NAME} ls \"{path}\" 2>&1 | head -1",
                )
                if "Permission denied" not in out and "No such" not in out:
                    accessible.append(path)
            except Exception:
                pass
        logger.info(
            f"Companion agent unlocked {len(accessible)} paths on {serial}",
            module="CompanionAgent",
        )
        return accessible

    async def uninstall(self, serial: str) -> bool:
        """
        Uninstall the companion agent from the device.
        Returns True on success.
        """
        try:
            adb = await self._get_adb()
            output = await adb.run_shell(
                serial, f"pm uninstall {PACKAGE_NAME} 2>&1"
            )
            success = "Success" in output
            if success:
                logger.info(
                    f"Companion agent uninstalled from {serial}", module="CompanionAgent"
                )
            else:
                logger.warning(
                    f"Companion agent uninstall returned: {output}",
                    module="CompanionAgent",
                )
            return success
        except Exception as exc:
            logger.error(
                f"uninstall failed for {serial}: {exc}", module="CompanionAgent"
            )
            return False
