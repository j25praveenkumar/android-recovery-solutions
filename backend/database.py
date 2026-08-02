"""
database.py — Async SQLite database manager using aiosqlite.
Singleton pattern, repository pattern for all tables.
"""

import asyncio
import aiosqlite
import json
from datetime import datetime
from typing import Any, Optional
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "app.db"


# ──────────────────────────────────────────────
# Singleton DB manager
# ──────────────────────────────────────────────

class DatabaseManager:
    """Singleton async SQLite manager."""

    _instance: Optional["DatabaseManager"] = None
    _lock = asyncio.Lock()

    def __init__(self) -> None:
        self._db: Optional[aiosqlite.Connection] = None

    @classmethod
    async def get_instance(cls) -> "DatabaseManager":
        """Return (or create) the singleton instance and ensure DB is open."""
        async with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
                await cls._instance._init()
        return cls._instance

    async def _init(self) -> None:
        """Open connection, enable WAL, create all tables."""
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(DB_PATH))
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA foreign_keys=ON")
        await self._create_tables()

    async def close(self) -> None:
        """Close the database connection."""
        if self._db:
            await self._db.close()
            self._db = None

    @property
    def db(self) -> aiosqlite.Connection:
        if self._db is None:
            raise RuntimeError("Database not initialised. Call get_instance() first.")
        return self._db

    # ──────────────────────────────────────────
    # Schema creation
    # ──────────────────────────────────────────

    async def _create_tables(self) -> None:
        """Create all application tables if they don't exist."""
        statements = [
            """
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                serial TEXT UNIQUE NOT NULL,
                model TEXT,
                android_version TEXT,
                root_status TEXT DEFAULT 'unknown',
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scan_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_serial TEXT,
                session_type TEXT,
                tier INTEGER,
                status TEXT DEFAULT 'pending',
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                total_files INTEGER DEFAULT 0,
                FOREIGN KEY (device_serial) REFERENCES devices(serial)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                device_serial TEXT,
                path TEXT NOT NULL,
                name TEXT,
                size INTEGER,
                file_type TEXT,
                category TEXT,
                sha256 TEXT,
                recovery_score INTEGER DEFAULT 0,
                recovery_rating TEXT,
                tier INTEGER,
                is_duplicate INTEGER DEFAULT 0,
                duplicate_of TEXT,
                is_corrupted INTEGER DEFAULT 0,
                file_status TEXT DEFAULT 'present',
                last_modified TIMESTAMP,
                discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES scan_sessions(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS recovery_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id INTEGER,
                device_serial TEXT,
                source_path TEXT,
                dest_path TEXT,
                status TEXT,
                verified INTEGER DEFAULT 0,
                sha256_before TEXT,
                sha256_after TEXT,
                recovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (file_id) REFERENCES files(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS capability_tier (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                tier_level INTEGER,
                reason TEXT,
                FOREIGN KEY (session_id) REFERENCES scan_sessions(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS analysis_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                device_serial TEXT,
                total_storage INTEGER,
                used_storage INTEGER,
                junk_size INTEGER,
                duplicate_count INTEGER,
                large_file_count INTEGER,
                category_breakdown TEXT,
                health_score INTEGER,
                recommendations TEXT,
                analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES scan_sessions(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT,
                module TEXT,
                message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
        ]
        async with self.db.executescript(
            "\n".join(s + ";" for s in statements)
        ):
            pass
        await self.db.commit()


# ──────────────────────────────────────────────
# Repository classes
# ──────────────────────────────────────────────

class DeviceRepository:
    """CRUD for the devices table."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def upsert(self, serial: str, model: str = "", android_version: str = "",
                     root_status: str = "unknown") -> None:
        await self._db.db.execute(
            """
            INSERT INTO devices (serial, model, android_version, root_status, last_seen)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(serial) DO UPDATE SET
                model=excluded.model,
                android_version=excluded.android_version,
                root_status=excluded.root_status,
                last_seen=CURRENT_TIMESTAMP
            """,
            (serial, model, android_version, root_status),
        )
        await self._db.db.commit()

    async def get(self, serial: str) -> Optional[dict]:
        async with self._db.db.execute(
            "SELECT * FROM devices WHERE serial=?", (serial,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

    async def list_all(self) -> list[dict]:
        async with self._db.db.execute("SELECT * FROM devices ORDER BY last_seen DESC") as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def delete(self, serial: str) -> None:
        await self._db.db.execute("DELETE FROM devices WHERE serial=?", (serial,))
        await self._db.db.commit()


class ScanSessionRepository:
    """CRUD for the scan_sessions table."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def create(self, device_serial: str, session_type: str, tier: int) -> int:
        async with self._db.db.execute(
            "INSERT INTO scan_sessions (device_serial, session_type, tier, status, started_at) "
            "VALUES (?, ?, ?, 'running', CURRENT_TIMESTAMP)",
            (device_serial, session_type, tier),
        ) as cur:
            await self._db.db.commit()
            return cur.lastrowid  # type: ignore[return-value]

    async def update_status(self, session_id: int, status: str,
                            total_files: Optional[int] = None) -> None:
        if total_files is not None:
            await self._db.db.execute(
                "UPDATE scan_sessions SET status=?, total_files=?, completed_at=CURRENT_TIMESTAMP "
                "WHERE id=?",
                (status, total_files, session_id),
            )
        else:
            await self._db.db.execute(
                "UPDATE scan_sessions SET status=? WHERE id=?",
                (status, session_id),
            )
        await self._db.db.commit()

    async def get(self, session_id: int) -> Optional[dict]:
        async with self._db.db.execute(
            "SELECT * FROM scan_sessions WHERE id=?", (session_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

    async def list_for_device(self, serial: str) -> list[dict]:
        async with self._db.db.execute(
            "SELECT * FROM scan_sessions WHERE device_serial=? ORDER BY started_at DESC",
            (serial,),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


class FileRepository:
    """CRUD for the files table."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def insert(self, **kwargs: Any) -> int:
        cols = ", ".join(kwargs.keys())
        placeholders = ", ".join("?" for _ in kwargs)
        async with self._db.db.execute(
            f"INSERT INTO files ({cols}) VALUES ({placeholders})",
            list(kwargs.values()),
        ) as cur:
            await self._db.db.commit()
            return cur.lastrowid  # type: ignore[return-value]

    async def bulk_insert(self, records: list[dict]) -> None:
        if not records:
            return
        cols = ", ".join(records[0].keys())
        placeholders = ", ".join("?" for _ in records[0])
        await self._db.db.executemany(
            f"INSERT INTO files ({cols}) VALUES ({placeholders})",
            [list(r.values()) for r in records],
        )
        await self._db.db.commit()

    async def get(self, file_id: int) -> Optional[dict]:
        async with self._db.db.execute(
            "SELECT * FROM files WHERE id=?", (file_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

    async def list_for_session(self, session_id: int) -> list[dict]:
        async with self._db.db.execute(
            "SELECT * FROM files WHERE session_id=? ORDER BY discovered_at", (session_id,)
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def update(self, file_id: int, **kwargs: Any) -> None:
        set_clause = ", ".join(f"{k}=?" for k in kwargs)
        await self._db.db.execute(
            f"UPDATE files SET {set_clause} WHERE id=?",
            [*kwargs.values(), file_id],
        )
        await self._db.db.commit()

    async def delete(self, file_id: int) -> None:
        await self._db.db.execute("DELETE FROM files WHERE id=?", (file_id,))
        await self._db.db.commit()


class RecoveryHistoryRepository:
    """CRUD for recovery_history."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def insert(self, **kwargs: Any) -> int:
        cols = ", ".join(kwargs.keys())
        placeholders = ", ".join("?" for _ in kwargs)
        async with self._db.db.execute(
            f"INSERT INTO recovery_history ({cols}) VALUES ({placeholders})",
            list(kwargs.values()),
        ) as cur:
            await self._db.db.commit()
            return cur.lastrowid  # type: ignore[return-value]

    async def list_for_session(self, device_serial: str) -> list[dict]:
        async with self._db.db.execute(
            "SELECT * FROM recovery_history WHERE device_serial=? ORDER BY recovered_at DESC",
            (device_serial,),
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def get(self, record_id: int) -> Optional[dict]:
        async with self._db.db.execute(
            "SELECT * FROM recovery_history WHERE id=?", (record_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


class AnalysisResultRepository:
    """CRUD for analysis_results."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def insert(self, session_id: int, device_serial: str,
                     total_storage: int, used_storage: int, junk_size: int,
                     duplicate_count: int, large_file_count: int,
                     category_breakdown: dict, health_score: int,
                     recommendations: list[str]) -> int:
        async with self._db.db.execute(
            """
            INSERT INTO analysis_results
            (session_id, device_serial, total_storage, used_storage, junk_size,
             duplicate_count, large_file_count, category_breakdown, health_score, recommendations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (session_id, device_serial, total_storage, used_storage, junk_size,
             duplicate_count, large_file_count,
             json.dumps(category_breakdown), health_score,
             json.dumps(recommendations)),
        ) as cur:
            await self._db.db.commit()
            return cur.lastrowid  # type: ignore[return-value]

    async def get_for_session(self, session_id: int) -> Optional[dict]:
        async with self._db.db.execute(
            "SELECT * FROM analysis_results WHERE session_id=? ORDER BY analyzed_at DESC LIMIT 1",
            (session_id,),
        ) as cur:
            row = await cur.fetchone()
            if not row:
                return None
            d = dict(row)
            d["category_breakdown"] = json.loads(d["category_breakdown"] or "{}")
            d["recommendations"] = json.loads(d["recommendations"] or "[]")
            return d


class SettingsRepository:
    """Key/value settings store."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def set(self, key: str, value: Any) -> None:
        await self._db.db.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )
        await self._db.db.commit()

    async def get(self, key: str, default: Any = None) -> Any:
        async with self._db.db.execute(
            "SELECT value FROM settings WHERE key=?", (key,)
        ) as cur:
            row = await cur.fetchone()
            if row is None:
                return default
            return json.loads(row["value"])

    async def get_all(self) -> dict:
        async with self._db.db.execute("SELECT key, value FROM settings") as cur:
            rows = await cur.fetchall()
            return {r["key"]: json.loads(r["value"]) for r in rows}

    async def delete(self, key: str) -> None:
        await self._db.db.execute("DELETE FROM settings WHERE key=?", (key,))
        await self._db.db.commit()


class LogRepository:
    """CRUD for the logs table."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def insert(self, level: str, module: str, message: str) -> None:
        await self._db.db.execute(
            "INSERT INTO logs (level, module, message) VALUES (?, ?, ?)",
            (level, module, message),
        )
        await self._db.db.commit()

    async def get_recent(self, limit: int = 100) -> list[dict]:
        async with self._db.db.execute(
            "SELECT * FROM logs ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cur:
            return [dict(r) for r in await cur.fetchall()]


# ──────────────────────────────────────────────
# Convenience accessor
# ──────────────────────────────────────────────

class Repositories:
    """Bundles all repositories for easy injection."""

    def __init__(self, db: DatabaseManager) -> None:
        self.devices = DeviceRepository(db)
        self.scan_sessions = ScanSessionRepository(db)
        self.files = FileRepository(db)
        self.recovery_history = RecoveryHistoryRepository(db)
        self.analysis_results = AnalysisResultRepository(db)
        self.settings = SettingsRepository(db)
        self.logs = LogRepository(db)


async def get_repositories() -> Repositories:
    """Return an initialised Repositories bundle (singleton DB)."""
    db = await DatabaseManager.get_instance()
    return Repositories(db)
