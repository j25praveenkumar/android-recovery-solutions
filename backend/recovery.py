"""
recovery.py — File recovery engine.
Queue-based async recovery with SHA-256 verification.
"""

import asyncio
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Awaitable, Optional

from adb_manager import ADBManager
from verifier import VerificationEngine
from logger import get_logger

logger = get_logger()

ProgressCallback = Callable[[int, int, str], Awaitable[None]]


@dataclass
class RecoveryResult:
    """Result of recovering a single file."""

    file_path: str
    dest_path: str
    success: bool
    sha256_before: str = ""
    sha256_after: str = ""
    verified: bool = False
    error_msg: str = ""

    def to_dict(self) -> dict:
        return {
            "file_path": self.file_path,
            "dest_path": self.dest_path,
            "success": self.success,
            "sha256_before": self.sha256_before,
            "sha256_after": self.sha256_after,
            "verified": self.verified,
            "error_msg": self.error_msg,
        }


@dataclass
class RecoveryTask:
    """Internal queue item for a recovery job."""

    serial: str
    source_path: str
    dest_dir: str
    session_id: int
    file_id: Optional[int] = None
    sha256_before: str = ""


class RecoveryEngine:
    """
    Queues and executes file recovery operations.
    Uses adb pull + SHA-256 verification for each file.
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None
        self._verifier = VerificationEngine()
        self._queue: asyncio.Queue[RecoveryTask] = asyncio.Queue()
        self._running = False
        self._cancel_event = asyncio.Event()
        self._completed: list[RecoveryResult] = []
        self._total = 0
        self._done = 0

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Single-file recovery
    # ──────────────────────────────────────────

    async def recover_file(
        self,
        serial: str,
        source_path: str,
        dest_dir: str,
        session_id: int,
        sha256_before: str = "",
    ) -> RecoveryResult:
        """
        Recover a single file from device to dest_dir using adb pull.
        Verifies integrity with SHA-256 after transfer.
        """
        adb = await self._get_adb()
        os.makedirs(dest_dir, exist_ok=True)

        filename = Path(source_path).name
        dest_path = str(Path(dest_dir) / filename)

        # Handle filename collisions
        dest_path = self._unique_dest(dest_path)

        try:
            ok = await adb.pull_file(serial, source_path, dest_path)
            if not ok:
                return RecoveryResult(
                    file_path=source_path,
                    dest_path=dest_path,
                    success=False,
                    error_msg="adb pull returned failure",
                )

            # Verify
            sha256_after = self._verifier.compute_sha256(dest_path)
            verified = False
            if sha256_before:
                verified = self._verifier.verify_recovery(sha256_before, dest_path)
            else:
                verified = bool(sha256_after)

            logger.info(
                f"Recovered {source_path} -> {dest_path} "
                f"(verified={verified})",
                module="RecoveryEngine",
            )
            return RecoveryResult(
                file_path=source_path,
                dest_path=dest_path,
                success=True,
                sha256_before=sha256_before,
                sha256_after=sha256_after,
                verified=verified,
            )
        except Exception as exc:
            logger.error(
                f"recover_file({source_path}) failed: {exc}", module="RecoveryEngine"
            )
            return RecoveryResult(
                file_path=source_path,
                dest_path=dest_path,
                success=False,
                error_msg=str(exc),
            )

    # ──────────────────────────────────────────
    # Batch recovery
    # ──────────────────────────────────────────

    async def recover_batch(
        self,
        serial: str,
        files: list[dict],
        dest_dir: str,
        session_id: int,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> list[RecoveryResult]:
        """
        Recover a list of files.
        Each item in `files` must have at least 'path', optionally 'sha256'.
        Calls progress_callback(done, total, current_path) after each file.
        """
        self._cancel_event.clear()
        self._running = True
        self._completed = []
        self._total = len(files)
        self._done = 0
        results: list[RecoveryResult] = []

        for idx, file_info in enumerate(files):
            if self._cancel_event.is_set():
                logger.info("Batch recovery cancelled", module="RecoveryEngine")
                break

            source_path = file_info.get("path", "")
            sha256_before = file_info.get("sha256", "")

            if not source_path:
                continue

            if progress_callback:
                await progress_callback(idx, self._total, source_path)

            result = await self.recover_file(
                serial, source_path, dest_dir, session_id, sha256_before
            )
            results.append(result)
            self._completed.append(result)
            self._done = idx + 1

        if progress_callback:
            await progress_callback(self._total, self._total, "done")

        self._running = False
        success_count = sum(1 for r in results if r.success)
        logger.info(
            f"Batch recovery complete: {success_count}/{len(results)} files recovered",
            module="RecoveryEngine",
        )
        return results

    # ──────────────────────────────────────────
    # Queue status / cancel
    # ──────────────────────────────────────────

    def get_queue_status(self) -> dict:
        """Return current recovery queue status."""
        return {
            "running": self._running,
            "total": self._total,
            "done": self._done,
            "remaining": max(0, self._total - self._done),
            "cancelled": self._cancel_event.is_set(),
            "completed_count": len(self._completed),
            "success_count": sum(1 for r in self._completed if r.success),
            "failed_count": sum(1 for r in self._completed if not r.success),
        }

    def cancel_recovery(self) -> None:
        """Signal the ongoing batch recovery to stop after the current file."""
        if self._running:
            self._cancel_event.set()
            logger.info("Recovery cancellation requested", module="RecoveryEngine")

    # ──────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────

    @staticmethod
    def _unique_dest(dest_path: str) -> str:
        """
        If dest_path already exists, append a counter suffix to avoid overwriting.
        E.g. photo.jpg -> photo_1.jpg -> photo_2.jpg
        """
        if not os.path.exists(dest_path):
            return dest_path
        p = Path(dest_path)
        stem, suffix = p.stem, p.suffix
        counter = 1
        while True:
            candidate = str(p.parent / f"{stem}_{counter}{suffix}")
            if not os.path.exists(candidate):
                return candidate
            counter += 1
