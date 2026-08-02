"""
api_server.py — FastAPI + WebSocket server (main entry point).
Wires together all engine classes and exposes REST + WS endpoints.
"""

import asyncio
import json
import os
import socket
from contextlib import asynccontextmanager
from typing import Optional

import uvicorn
from fastapi import (
    BackgroundTasks,
    FastAPI,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ── Engine imports ─────────────────────────────────────────────────────────
from database import DatabaseManager, get_repositories
from logger import get_logger
from adb_manager import ADBManager
from device_engine import DeviceEngine
from root_detector import RootDetector
from storage_engine import StorageEngine
from scanner import QuickScanner, DeepScanner
from metadata import MetadataEngine
from classifier import FileClassifier
from analysis_engine import IntelligentAnalysisEngine, FileInfo
from preview import PreviewEngine
from recovery import RecoveryEngine
from verifier import VerificationEngine
from report import ReportEngine
from companion_agent import CompanionAgentManager

logger = get_logger()

# ─────────────────────────────────────────────────────────────────────────────
# Singleton engine instances (created once at startup)
# ─────────────────────────────────────────────────────────────────────────────
_device_engine = DeviceEngine()
_root_detector = RootDetector()
_storage_engine = StorageEngine()
_quick_scanner = QuickScanner()
_deep_scanner = DeepScanner()
_metadata_engine = MetadataEngine()
_classifier = FileClassifier()
_analysis_engine = IntelligentAnalysisEngine()
_preview_engine = PreviewEngine()
_recovery_engine = RecoveryEngine()
_verifier = VerificationEngine()
_report_engine = ReportEngine()
_companion_manager = CompanionAgentManager()

# Shared repositories reference (set after DB init)
_repos = None


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket connection manager (Observer pattern)
# ─────────────────────────────────────────────────────────────────────────────

class ConnectionManager:
    """Manages active WebSocket connections and message broadcasting."""

    def __init__(self) -> None:
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, client_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info(f"WebSocket client connected: {client_id}", module="WSManager")

    def disconnect(self, client_id: str) -> None:
        self.active_connections.pop(client_id, None)
        logger.info(f"WebSocket client disconnected: {client_id}", module="WSManager")

    async def send_to(self, client_id: str, message: dict) -> None:
        """Send a message to a specific client."""
        ws = self.active_connections.get(client_id)
        if ws:
            try:
                await ws.send_text(json.dumps(message))
            except Exception as exc:
                logger.warning(
                    f"send_to {client_id} failed: {exc}", module="WSManager"
                )
                self.disconnect(client_id)

    async def broadcast(self, message: dict) -> None:
        """Broadcast a message to all connected clients."""
        dead: list[str] = []
        for cid, ws in list(self.active_connections.items()):
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(cid)


ws_manager = ConnectionManager()


# ─────────────────────────────────────────────────────────────────────────────
# Lifespan (startup / shutdown)
# ─────────────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise DB, logger, and repositories on startup."""
    global _repos
    logger.info("Starting Android Recovery Solutions backend…", module="api_server")
    db = await DatabaseManager.get_instance()
    _repos = await get_repositories()
    logger.set_repositories(_repos)
    _report_engine.set_repositories(_repos)
    logger.info("Database initialised", module="api_server")
    yield
    logger.info("Shutting down backend…", module="api_server")
    await db.close()


# ─────────────────────────────────────────────────────────────────────────────
# App setup
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Android Recovery Solutions API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "app://.",          # Electron renderer
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Request / response models
# ─────────────────────────────────────────────────────────────────────────────

class ScanRequest(BaseModel):
    serial: str

class RecoverRequest(BaseModel):
    serial: str
    file_ids: list[int]
    dest_dir: str

class SettingsUpdateRequest(BaseModel):
    settings: dict


# ─────────────────────────────────────────────────────────────────────────────
# Helper: build FileInfo from DB row
# ─────────────────────────────────────────────────────────────────────────────

def _db_row_to_file_info(row: dict) -> FileInfo:
    return FileInfo(
        id=row.get("id", 0),
        path=row.get("path", ""),
        name=row.get("name", ""),
        size=row.get("size", 0) or 0,
        file_type=row.get("file_type", ""),
        category=row.get("category", "Other"),
        sha256=row.get("sha256", ""),
        valid_header=bool(row.get("is_corrupted", 0) == 0),
        metadata_available=bool(row.get("last_modified")),
    )


# ─────────────────────────────────────────────────────────────────────────────
# REST endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Simple liveness check."""
    return {"status": "ok", "version": "1.0.0"}


# ── Devices ──────────────────────────────────────────────────────────────────

@app.get("/devices")
async def list_devices():
    """Return full info for all connected ADB devices."""
    try:
        devices = await _device_engine.detect_devices()
        result = []
        for d in devices:
            info = d.to_dict()
            # Tier
            tier = await _root_detector.get_capability_tier(d.serial)
            info["tier"] = tier
            info["tier_description"] = _root_detector.get_tier_description(tier)
            # Upsert in DB
            if _repos:
                await _repos.devices.upsert(
                    serial=d.serial,
                    model=d.model,
                    android_version=d.android_version,
                    root_status="rooted" if tier == 3 else "not_rooted",
                )
            result.append(info)
        return {"devices": result}
    except Exception as exc:
        logger.error(f"list_devices error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/devices/{serial}")
async def get_device(serial: str):
    """Return detailed info for a single device."""
    try:
        device = await _device_engine.get_device_details(serial)
        tier = await _root_detector.get_capability_tier(serial)
        storage = await _storage_engine.get_storage_info(serial)
        info = device.to_dict()
        info["tier"] = tier
        info["tier_description"] = _root_detector.get_tier_description(tier)
        info["storage"] = {
            "total": storage.total,
            "used": storage.used,
            "free": storage.free,
            "breakdown": storage.breakdown,
            "sd_card": storage.sd_card_present,
            "sd_card_path": storage.sd_card_path,
        }
        return info
    except Exception as exc:
        logger.error(f"get_device({serial}) error: {exc}", module="api_server")
        raise HTTPException(status_code=404, detail=str(exc))


# ── Scans ─────────────────────────────────────────────────────────────────────

@app.post("/scan/quick")
async def start_quick_scan(req: ScanRequest, background_tasks: BackgroundTasks):
    """Start a quick scan in the background. Returns session_id."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        tier = await _root_detector.get_capability_tier(req.serial)
        session_id = await _repos.scan_sessions.create(req.serial, "quick", tier)
        background_tasks.add_task(_run_quick_scan, req.serial, session_id)
        return {"session_id": session_id, "status": "started", "tier": tier}
    except Exception as exc:
        logger.error(f"start_quick_scan error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/scan/deep")
async def start_deep_scan(req: ScanRequest, background_tasks: BackgroundTasks):
    """Start a deep scan (root-gated). Returns session_id."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        tier = await _root_detector.get_capability_tier(req.serial)
        if tier < 3:
            raise HTTPException(
                status_code=403,
                detail=f"Deep scan requires root (Tier 3). Device is Tier {tier}.",
            )
        session_id = await _repos.scan_sessions.create(req.serial, "deep", tier)
        background_tasks.add_task(_run_deep_scan, req.serial, session_id)
        return {"session_id": session_id, "status": "started", "tier": tier}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"start_deep_scan error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/scan/{session_id}/status")
async def get_scan_status(session_id: int):
    """Return progress and status for a scan session."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    session = await _repos.scan_sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    return session


@app.get("/scan/{session_id}/files")
async def get_scan_files(session_id: int):
    """Return all files discovered in a scan session."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    files = await _repos.files.list_for_session(session_id)
    return {"session_id": session_id, "total": len(files), "files": files}


# ── Individual files ──────────────────────────────────────────────────────────

@app.get("/files/{file_id}")
async def get_file(file_id: int):
    """Return a single file record."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    file_row = await _repos.files.get(file_id)
    if not file_row:
        raise HTTPException(status_code=404, detail=f"File {file_id} not found")
    return file_row


@app.post("/files/{file_id}/preview")
async def get_file_preview(file_id: int):
    """Generate and return a base64 thumbnail for a file."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    file_row = await _repos.files.get(file_id)
    if not file_row:
        raise HTTPException(status_code=404, detail=f"File {file_id} not found")

    serial = file_row.get("device_serial", "")
    path = file_row.get("path", "")
    file_type = file_row.get("file_type", "")

    if not serial or not path:
        raise HTTPException(status_code=400, detail="File has no device/path info")

    try:
        b64 = await _preview_engine.generate_preview(serial, path, file_type)
        if b64 is None:
            raise HTTPException(
                status_code=422, detail="Preview could not be generated for this file type"
            )
        return {"file_id": file_id, "preview": b64}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"get_file_preview({file_id}) error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


# ── Recovery ──────────────────────────────────────────────────────────────────

@app.post("/recover")
async def start_recovery(req: RecoverRequest, background_tasks: BackgroundTasks):
    """Start batch recovery for a list of file IDs."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        # Build file list from DB
        files: list[dict] = []
        for fid in req.file_ids:
            row = await _repos.files.get(fid)
            if row:
                files.append({
                    "id": row["id"],
                    "path": row["path"],
                    "sha256": row.get("sha256", ""),
                })

        if not files:
            raise HTTPException(status_code=400, detail="No valid files found for the given IDs")

        # Create a session entry to track recovery
        session_id = await _repos.scan_sessions.create(req.serial, "recovery", 0)

        background_tasks.add_task(
            _run_recovery, req.serial, files, req.dest_dir, session_id
        )
        return {"session_id": session_id, "status": "started", "file_count": len(files)}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"start_recovery error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/recover/{session_id}/status")
async def get_recovery_status(session_id: int):
    """Return current recovery queue status."""
    queue_status = _recovery_engine.get_queue_status()
    session = None
    if _repos:
        session = await _repos.scan_sessions.get(session_id)
    return {
        "session_id": session_id,
        "session": session,
        "queue": queue_status,
    }


# ── Analysis ──────────────────────────────────────────────────────────────────

@app.get("/analysis/{session_id}")
async def get_analysis(session_id: int):
    """Return the analysis report for a session."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        report = await _report_engine.generate_analysis_report(session_id)
        return report
    except Exception as exc:
        logger.error(f"get_analysis({session_id}) error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


# ── Full report ───────────────────────────────────────────────────────────────

@app.get("/report/{session_id}")
async def get_full_report(session_id: int):
    """Return the complete session report (scan + analysis + recovery)."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        scan_report = await _report_engine.generate_scan_report(session_id)
        analysis_report = await _report_engine.generate_analysis_report(session_id)
        recovery_report = await _report_engine.generate_recovery_report(session_id)
        return {
            "session_id": session_id,
            "scan": scan_report,
            "analysis": analysis_report,
            "recovery": recovery_report,
        }
    except Exception as exc:
        logger.error(f"get_full_report({session_id}) error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


# ── Settings ──────────────────────────────────────────────────────────────────

@app.post("/settings")
async def update_settings(req: SettingsUpdateRequest):
    """Persist one or more settings key/value pairs."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        for key, value in req.settings.items():
            await _repos.settings.set(key, value)
        return {"status": "ok", "updated": list(req.settings.keys())}
    except Exception as exc:
        logger.error(f"update_settings error: {exc}", module="api_server")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/settings")
async def get_settings():
    """Return all stored settings."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        return await _repos.settings.get_all()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Logs ─────────────────────────────────────────────────────────────────────

@app.get("/logs")
async def get_logs(limit: int = 100):
    """Return the most recent log entries."""
    if not _repos:
        raise HTTPException(status_code=503, detail="Database not ready")
    try:
        logs = await _repos.logs.get_recent(limit)
        return {"logs": logs, "count": len(logs)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    """
    WebSocket endpoint for real-time event streaming.
    Message format: {"type": "<event_type>", "data": {...}}

    Event types:
      - scan_progress
      - recovery_progress
      - device_event
      - error
    """
    await ws_manager.connect(client_id, websocket)
    try:
        while True:
            # Keep connection alive; client can send pings
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
                if msg.get("type") == "ping":
                    await ws_manager.send_to(
                        client_id, {"type": "pong", "data": {}}
                    )
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        ws_manager.disconnect(client_id)


# ─────────────────────────────────────────────────────────────────────────────
# Background task implementations
# ─────────────────────────────────────────────────────────────────────────────

async def _run_quick_scan(serial: str, session_id: int) -> None:
    """Background task: run quick scan and persist results."""
    try:
        async def _progress(current: int, total: int, path: str) -> None:
            await ws_manager.broadcast({
                "type": "scan_progress",
                "data": {
                    "session_id": session_id,
                    "current": current,
                    "total": total,
                    "current_path": path,
                    "scan_type": "quick",
                },
            })

        files = await _quick_scanner.scan(serial, session_id, _progress)

        # Persist files to DB
        if _repos and files:
            records = [
                {
                    "session_id": session_id,
                    "device_serial": serial,
                    "path": f.path,
                    "name": f.name,
                    "size": f.size,
                    "file_type": f.extension.upper(),
                    "category": f.category,
                    "last_modified": f.modified_time,
                    "file_status": f.file_status,
                }
                for f in files
            ]
            await _repos.files.bulk_insert(records)

            await _repos.scan_sessions.update_status(
                session_id, "completed", total_files=len(files)
            )

        # Run analysis
        await _run_analysis(serial, session_id, files)

        await ws_manager.broadcast({
            "type": "scan_progress",
            "data": {
                "session_id": session_id,
                "status": "completed",
                "total_files": len(files),
            },
        })
        logger.info(
            f"Quick scan session {session_id} complete: {len(files)} files",
            module="api_server",
        )
    except Exception as exc:
        logger.error(f"_run_quick_scan error: {exc}", module="api_server")
        if _repos:
            await _repos.scan_sessions.update_status(session_id, "failed")
        await ws_manager.broadcast({
            "type": "error",
            "data": {"session_id": session_id, "message": str(exc)},
        })


async def _run_deep_scan(serial: str, session_id: int) -> None:
    """Background task: run deep scan (root required) and persist results."""
    try:
        async def _progress(current: int, total: int, path: str) -> None:
            await ws_manager.broadcast({
                "type": "scan_progress",
                "data": {
                    "session_id": session_id,
                    "current": current,
                    "total": total,
                    "current_path": path,
                    "scan_type": "deep",
                },
            })

        files = await _deep_scanner.deep_scan(
            serial, session_id, _progress, is_rooted=True
        )

        if _repos and files:
            records = [
                {
                    "session_id": session_id,
                    "device_serial": serial,
                    "path": f.path,
                    "name": f.name,
                    "size": f.size,
                    "file_type": f.extension.upper(),
                    "category": f.category,
                    "last_modified": f.modified_time,
                    "file_status": f.file_status,
                }
                for f in files
            ]
            await _repos.files.bulk_insert(records)
            await _repos.scan_sessions.update_status(
                session_id, "completed", total_files=len(files)
            )

        await _run_analysis(serial, session_id, files)

        await ws_manager.broadcast({
            "type": "scan_progress",
            "data": {
                "session_id": session_id,
                "status": "completed",
                "total_files": len(files),
            },
        })
    except PermissionError as exc:
        if _repos:
            await _repos.scan_sessions.update_status(session_id, "failed")
        await ws_manager.broadcast({
            "type": "error",
            "data": {"session_id": session_id, "message": str(exc)},
        })
    except Exception as exc:
        logger.error(f"_run_deep_scan error: {exc}", module="api_server")
        if _repos:
            await _repos.scan_sessions.update_status(session_id, "failed")
        await ws_manager.broadcast({
            "type": "error",
            "data": {"session_id": session_id, "message": str(exc)},
        })


async def _run_analysis(serial: str, session_id: int, scanned_files) -> None:
    """Run the analysis engine on scanned files and persist results."""
    try:
        from scanner import ScannedFile
        from storage_engine import StorageInfo

        storage_info = await _storage_engine.get_storage_info(serial)

        file_infos = [
            FileInfo(
                id=0,
                path=f.path,
                name=f.name,
                size=f.size,
                file_type=f.extension.upper(),
                category=f.category,
                valid_header=False,
                metadata_available=bool(f.modified_time),
            )
            for f in scanned_files
        ]

        report = _analysis_engine.analyze_session(
            session_id, serial, file_infos, storage_info
        )

        if _repos:
            await _repos.analysis_results.insert(
                session_id=session_id,
                device_serial=serial,
                total_storage=report.total_storage,
                used_storage=report.used_storage,
                junk_size=report.junk_size,
                duplicate_count=report.duplicate_count,
                large_file_count=report.large_file_count,
                category_breakdown=report.category_breakdown,
                health_score=report.health_score,
                recommendations=report.recommendations,
            )
    except Exception as exc:
        logger.error(f"_run_analysis error: {exc}", module="api_server")


async def _run_recovery(
    serial: str, files: list[dict], dest_dir: str, session_id: int
) -> None:
    """Background task: run batch file recovery."""
    try:
        async def _progress(current: int, total: int, path: str) -> None:
            await ws_manager.broadcast({
                "type": "recovery_progress",
                "data": {
                    "session_id": session_id,
                    "current": current,
                    "total": total,
                    "current_file": path,
                },
            })

        results = await _recovery_engine.recover_batch(
            serial, files, dest_dir, session_id, _progress
        )

        # Persist each result to recovery_history
        if _repos:
            for result in results:
                await _repos.recovery_history.insert(
                    device_serial=serial,
                    source_path=result.file_path,
                    dest_path=result.dest_path,
                    status="success" if result.success else "failed",
                    verified=int(result.verified),
                    sha256_before=result.sha256_before,
                    sha256_after=result.sha256_after,
                )
            await _repos.scan_sessions.update_status(session_id, "completed")

        success_count = sum(1 for r in results if r.success)
        await ws_manager.broadcast({
            "type": "recovery_progress",
            "data": {
                "session_id": session_id,
                "status": "completed",
                "total": len(results),
                "success": success_count,
                "failed": len(results) - success_count,
            },
        })
    except Exception as exc:
        logger.error(f"_run_recovery error: {exc}", module="api_server")
        if _repos:
            await _repos.scan_sessions.update_status(session_id, "failed")
        await ws_manager.broadcast({
            "type": "error",
            "data": {"session_id": session_id, "message": str(exc)},
        })


# ─────────────────────────────────────────────────────────────────────────────
# Port selection and entry point
# ─────────────────────────────────────────────────────────────────────────────

def _find_free_port(preferred: int = 8765) -> int:
    """Return preferred port if free, otherwise find a random free port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]


if __name__ == "__main__":
    port = _find_free_port(8765)
    logger.info(f"Starting server on http://127.0.0.1:{port}", module="api_server")
    uvicorn.run(
        "api_server:app",
        host="127.0.0.1",
        port=port,
        reload=False,
        log_level="info",
    )
