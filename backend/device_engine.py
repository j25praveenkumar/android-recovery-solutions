"""
device_engine.py — Device Detection Engine.
Builds DeviceInfo objects from ADB data and manages device sessions.
"""

import asyncio
from dataclasses import dataclass, field
from typing import Optional

from adb_manager import ADBManager
from logger import get_logger

logger = get_logger()


@dataclass
class DeviceInfo:
    """Full information about a connected Android device."""

    serial: str
    model: str = "Unknown"
    android_version: str = "Unknown"
    manufacturer: str = "Unknown"
    battery_level: int = -1
    storage_total: int = 0
    storage_used: int = 0
    storage_free: int = 0
    root_status: str = "unknown"

    def to_dict(self) -> dict:
        return {
            "serial": self.serial,
            "model": self.model,
            "android_version": self.android_version,
            "manufacturer": self.manufacturer,
            "battery_level": self.battery_level,
            "storage_total": self.storage_total,
            "storage_used": self.storage_used,
            "storage_free": self.storage_free,
            "root_status": self.root_status,
        }


@dataclass
class DeviceSession:
    """Represents an active scan/analysis session for a device."""

    session_id: int
    serial: str
    session_type: str
    tier: int
    device_info: Optional[DeviceInfo] = None


class DeviceEngine:
    """
    Detects connected Android devices and builds DeviceInfo records.
    Uses the factory pattern for creating device sessions.
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Device detection
    # ──────────────────────────────────────────

    async def detect_devices(self) -> list[DeviceInfo]:
        """
        Return a DeviceInfo list for every currently connected ADB device.
        Fetches basic info, battery level and storage for each.
        """
        adb = await self._get_adb()
        serials: list[str] = await adb.get_devices()

        tasks = [self.get_device_details(serial) for serial in serials]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        devices: list[DeviceInfo] = []
        for serial, result in zip(serials, results):
            if isinstance(result, Exception):
                logger.error(
                    f"Failed to get details for {serial}: {result}",
                    module="DeviceEngine",
                )
            else:
                devices.append(result)  # type: ignore[arg-type]
        return devices

    async def get_device_details(self, serial: str) -> DeviceInfo:
        """
        Build a full DeviceInfo for a single device serial.
        Queries model, version, battery level, and storage via ADB.
        """
        adb = await self._get_adb()
        raw = await adb.get_device_info(serial)

        battery_level = await self._get_battery_level(adb, serial)

        storage_info = raw.get("storage_info", {})

        return DeviceInfo(
            serial=serial,
            model=raw.get("model", "Unknown"),
            android_version=raw.get("android_version", "Unknown"),
            manufacturer=raw.get("manufacturer", "Unknown"),
            battery_level=battery_level,
            storage_total=storage_info.get("total", 0),
            storage_used=storage_info.get("used", 0),
            storage_free=storage_info.get("free", 0),
        )

    # ──────────────────────────────────────────
    # Factory — session creation
    # ──────────────────────────────────────────

    def create_session(
        self,
        session_id: int,
        serial: str,
        session_type: str,
        tier: int,
        device_info: Optional[DeviceInfo] = None,
    ) -> DeviceSession:
        """
        Factory method — create a DeviceSession object.
        session_type: 'quick' | 'deep' | 'analysis'
        tier: 1 | 2 | 3
        """
        return DeviceSession(
            session_id=session_id,
            serial=serial,
            session_type=session_type,
            tier=tier,
            device_info=device_info,
        )

    # ──────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────

    async def _get_battery_level(self, adb: ADBManager, serial: str) -> int:
        """Parse battery level from adb shell dumpsys battery."""
        try:
            output = await adb.run_shell(serial, "dumpsys battery | grep level")
            for line in output.splitlines():
                if "level" in line:
                    parts = line.split(":")
                    if len(parts) == 2:
                        return int(parts[1].strip())
        except Exception as exc:
            logger.warning(
                f"Battery level unavailable for {serial}: {exc}",
                module="DeviceEngine",
            )
        return -1
