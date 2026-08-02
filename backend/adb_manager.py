"""
adb_manager.py — ADB device manager using adbutils.
Singleton pattern, all public methods are async-safe.
Uses adb shell getprop for device info (works on all Android versions).
"""

import asyncio
import os
from functools import wraps
from typing import Any, Optional

from adbutils import AdbClient, AdbDevice

from logger import get_logger

logger = get_logger()


def _run_in_executor(func):
    """Decorator: run a blocking adbutils call in a thread-pool executor."""
    @wraps(func)
    async def wrapper(self, *args, **kwargs):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, lambda: func(self, *args, **kwargs))
    return wrapper


class ADBManager:
    """
    Singleton wrapper around adbutils.
    All public methods return awaitable coroutines.
    """

    _instance: Optional["ADBManager"] = None
    _lock = asyncio.Lock()

    def __new__(cls) -> "ADBManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = AdbClient(host="127.0.0.1", port=5037)
        return cls._instance

    @classmethod
    async def get_instance(cls) -> "ADBManager":
        async with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
        return cls._instance

    # ─────────────────────────────────────────
    # Device listing
    # ─────────────────────────────────────────

    @_run_in_executor
    def get_devices(self) -> list[str]:
        """Return list of connected device serials."""
        try:
            devices = self._client.device_list()
            serials = [d.serial for d in devices]
            logger.info(f"ADB devices found: {serials}", module="ADBManager")
            return serials
        except Exception as exc:
            logger.error(f"get_devices failed: {exc}", module="ADBManager")
            return []

    # ─────────────────────────────────────────
    # Device info  — uses shell getprop (reliable on all Android)
    # ─────────────────────────────────────────

    @_run_in_executor
    def get_device_info(self, serial: str) -> dict:
        """
        Return model, manufacturer, android_version, storage_info.
        Uses 'adb shell getprop' — works on every Android version.
        """
        try:
            device: AdbDevice = self._client.device(serial)

            # Batch all getprop in one shell call to reduce round-trips
            props_out = device.shell(
                "getprop ro.product.model ; "
                "getprop ro.product.manufacturer ; "
                "getprop ro.build.version.release ; "
                "getprop ro.product.brand ; "
                "getprop ro.product.name"
            )
            lines = [l.strip() for l in props_out.splitlines() if l.strip()]

            model        = lines[0] if len(lines) > 0 else "Unknown"
            manufacturer = lines[1] if len(lines) > 1 else "Unknown"
            android_ver  = lines[2] if len(lines) > 2 else "Unknown"
            brand        = lines[3] if len(lines) > 3 else ""
            name         = lines[4] if len(lines) > 4 else ""

            # Use brand+model if manufacturer looks generic
            if manufacturer.lower() in ("unknown", "") and brand:
                manufacturer = brand

            # Storage via df — try multiple mount points
            storage_info: dict[str, Any] = {"total": 0, "used": 0, "free": 0}
            for mount in ["/sdcard", "/storage/emulated/0", "/data"]:
                try:
                    df_out = device.shell(f"df -k {mount} 2>/dev/null")
                    for line in df_out.splitlines():
                        parts = line.split()
                        # df output: Filesystem  1K-blocks  Used  Available  Use%  Mounted
                        if len(parts) >= 4 and parts[0] not in ("Filesystem",):
                            try:
                                total = int(parts[1]) * 1024
                                used  = int(parts[2]) * 1024
                                free  = int(parts[3]) * 1024
                                if total > 0:
                                    storage_info = {"total": total, "used": used, "free": free}
                                    break
                            except (ValueError, IndexError):
                                continue
                    if storage_info["total"] > 0:
                        break
                except Exception:
                    continue

            return {
                "serial": serial,
                "model": model or "Unknown",
                "manufacturer": manufacturer or "Unknown",
                "android_version": android_ver or "Unknown",
                "storage_info": storage_info,
            }

        except Exception as exc:
            logger.error(f"get_device_info({serial}) failed: {exc}", module="ADBManager")
            return {
                "serial": serial,
                "model": "Unknown",
                "manufacturer": "Unknown",
                "android_version": "Unknown",
                "storage_info": {"total": 0, "used": 0, "free": 0},
            }

    # ─────────────────────────────────────────
    # Shell
    # ─────────────────────────────────────────

    @_run_in_executor
    def run_shell(self, serial: str, command: str) -> str:
        """Run an adb shell command and return stdout as string."""
        try:
            device: AdbDevice = self._client.device(serial)
            output = device.shell(command)
            if isinstance(output, bytes):
                return output.decode("utf-8", errors="replace")
            return output or ""
        except Exception as exc:
            logger.error(f"run_shell({serial}) failed: {exc}", module="ADBManager")
            return ""

    # ─────────────────────────────────────────
    # File transfer
    # ─────────────────────────────────────────

    @_run_in_executor
    def pull_file(self, serial: str, remote: str, local: str) -> bool:
        """Pull a remote file from device to local path."""
        try:
            local_dir = os.path.dirname(local)
            if local_dir:
                os.makedirs(local_dir, exist_ok=True)
            device: AdbDevice = self._client.device(serial)
            device.sync.pull(remote, local)
            return True
        except Exception as exc:
            logger.error(f"pull_file({serial}, {remote}) failed: {exc}", module="ADBManager")
            return False

    @_run_in_executor
    def push_file(self, serial: str, local: str, remote: str) -> bool:
        """Push a local file to device."""
        try:
            device: AdbDevice = self._client.device(serial)
            device.sync.push(local, remote)
            return True
        except Exception as exc:
            logger.error(f"push_file failed: {exc}", module="ADBManager")
            return False

    @_run_in_executor
    def install_apk(self, serial: str, apk_path: str) -> bool:
        """Install APK on device."""
        try:
            device: AdbDevice = self._client.device(serial)
            device.install(apk_path)
            return True
        except Exception as exc:
            logger.error(f"install_apk({serial}) failed: {exc}", module="ADBManager")
            return False

    @_run_in_executor
    def connect_device(self, serial: str) -> bool:
        try:
            self._client.connect(serial)
            return True
        except Exception as exc:
            logger.error(f"connect_device({serial}) failed: {exc}", module="ADBManager")
            return False

    @_run_in_executor
    def disconnect_device(self, serial: str) -> bool:
        try:
            self._client.disconnect(serial)
            return True
        except Exception as exc:
            logger.error(f"disconnect_device({serial}) failed: {exc}", module="ADBManager")
            return False
