"""
logger.py — Singleton application logger.
Writes to console + logs/app.log, and persists to DB logs table.
"""

import asyncio
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional


LOG_DIR = Path(__file__).parent / "logs"
LOG_FILE = LOG_DIR / "app.log"


class AppLogger:
    """
    Singleton logger that writes to console, rotating file,
    and optionally persists records to the database.
    """

    _instance: Optional["AppLogger"] = None

    def __new__(cls) -> "AppLogger":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialised = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialised:
            return
        self._initialised = True
        self._repos = None  # set later via set_repositories()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        LOG_DIR.mkdir(parents=True, exist_ok=True)

        self._logger = logging.getLogger("android_recovery")
        self._logger.setLevel(logging.DEBUG)

        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)-8s [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.DEBUG)
        ch.setFormatter(formatter)

        # Rotating file handler (5 MB × 3 backups)
        fh = RotatingFileHandler(
            LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(formatter)

        self._logger.addHandler(ch)
        self._logger.addHandler(fh)

    def set_repositories(self, repos) -> None:  # type: ignore[override]
        """Inject the Repositories bundle so logs can be persisted to DB."""
        self._repos = repos

    # ──────────────────────────────────────────
    # Private helpers
    # ──────────────────────────────────────────

    def _save_to_db(self, level: str, module: str, message: str) -> None:
        """Fire-and-forget DB persistence (non-blocking)."""
        if self._repos is None:
            return
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.ensure_future(
                    self._repos.logs.insert(level, module, message)
                )
        except RuntimeError:
            pass  # No event loop — skip DB write

    # ──────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────

    def debug(self, message: str, module: str = "app") -> None:
        """Log at DEBUG level."""
        self._logger.debug("[%s] %s", module, message)
        self._save_to_db("DEBUG", module, message)

    def info(self, message: str, module: str = "app") -> None:
        """Log at INFO level."""
        self._logger.info("[%s] %s", module, message)
        self._save_to_db("INFO", module, message)

    def warning(self, message: str, module: str = "app") -> None:
        """Log at WARNING level."""
        self._logger.warning("[%s] %s", module, message)
        self._save_to_db("WARNING", module, message)

    def error(self, message: str, module: str = "app") -> None:
        """Log at ERROR level."""
        self._logger.error("[%s] %s", module, message)
        self._save_to_db("ERROR", module, message)


def get_logger() -> AppLogger:
    """Return the singleton AppLogger instance."""
    return AppLogger()
