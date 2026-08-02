"""
report.py — Reporting engine.
Generates scan, recovery, and analysis reports as dicts or text.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from logger import get_logger

logger = get_logger()

REPORTS_DIR = Path(__file__).parent / "reports"


class ReportEngine:
    """
    Generates structured and human-readable reports for scan and recovery sessions.
    All report data is sourced from the database repositories.
    """

    def __init__(self, repos=None) -> None:  # type: ignore[assignment]
        """
        repos — an initialised Repositories bundle (injected at startup).
        Can be None if reports are built directly from supplied data.
        """
        self._repos = repos
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    def set_repositories(self, repos) -> None:  # type: ignore[override]
        self._repos = repos

    # ──────────────────────────────────────────
    # Report generators
    # ──────────────────────────────────────────

    async def generate_scan_report(self, session_id: int) -> dict:
        """
        Build a complete scan summary for a session.
        Returns a dict with session meta + file statistics.
        """
        if not self._repos:
            return {"error": "Repositories not initialised"}

        session = await self._repos.scan_sessions.get(session_id)
        if not session:
            return {"error": f"Session {session_id} not found"}

        files = await self._repos.files.list_for_session(session_id)

        category_counts: dict[str, int] = {}
        category_sizes: dict[str, int] = {}
        for f in files:
            cat = f.get("category", "Other") or "Other"
            category_counts[cat] = category_counts.get(cat, 0) + 1
            category_sizes[cat] = category_sizes.get(cat, 0) + (f.get("size") or 0)

        total_size = sum(f.get("size", 0) or 0 for f in files)

        report = {
            "report_type": "scan",
            "session_id": session_id,
            "device_serial": session.get("device_serial"),
            "session_type": session.get("session_type"),
            "tier": session.get("tier"),
            "status": session.get("status"),
            "started_at": session.get("started_at"),
            "completed_at": session.get("completed_at"),
            "total_files": len(files),
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "category_counts": category_counts,
            "category_sizes_bytes": category_sizes,
            "generated_at": datetime.utcnow().isoformat(),
        }

        logger.info(
            f"Scan report generated for session {session_id}", module="ReportEngine"
        )
        return report

    async def generate_recovery_report(self, session_id: int) -> dict:
        """
        Build a recovery summary: success/fail breakdown, sizes, hashes.
        Uses recovery_history linked to a device serial via the session.
        """
        if not self._repos:
            return {"error": "Repositories not initialised"}

        session = await self._repos.scan_sessions.get(session_id)
        if not session:
            return {"error": f"Session {session_id} not found"}

        serial = session.get("device_serial", "")
        history = await self._repos.recovery_history.list_for_session(serial)

        # Filter to records belonging to this session's files (best effort)
        successful = [r for r in history if r.get("status") == "success"]
        failed = [r for r in history if r.get("status") != "success"]
        verified = [r for r in successful if r.get("verified")]

        report = {
            "report_type": "recovery",
            "session_id": session_id,
            "device_serial": serial,
            "total_attempted": len(history),
            "successful": len(successful),
            "failed": len(failed),
            "verified": len(verified),
            "success_rate": (
                round(len(successful) / len(history) * 100, 1) if history else 0
            ),
            "records": history,
            "generated_at": datetime.utcnow().isoformat(),
        }

        logger.info(
            f"Recovery report generated for session {session_id}", module="ReportEngine"
        )
        return report

    async def generate_analysis_report(self, session_id: int) -> dict:
        """
        Return the stored IntelligentAnalysisEngine output for a session.
        """
        if not self._repos:
            return {"error": "Repositories not initialised"}

        analysis = await self._repos.analysis_results.get_for_session(session_id)
        if not analysis:
            return {"error": f"No analysis found for session {session_id}"}

        report = {
            "report_type": "analysis",
            "session_id": session_id,
            **analysis,
            "generated_at": datetime.utcnow().isoformat(),
        }

        logger.info(
            f"Analysis report generated for session {session_id}", module="ReportEngine"
        )
        return report

    # ──────────────────────────────────────────
    # Persistence
    # ──────────────────────────────────────────

    def save_report_json(self, report: dict, path: Optional[str] = None) -> str:
        """
        Persist a report dict as a JSON file in the reports/ folder.
        Auto-generates a timestamped filename if path is None.
        Returns the absolute path of the saved file.
        """
        if path is None:
            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            rtype = report.get("report_type", "report")
            sid = report.get("session_id", "0")
            filename = f"{rtype}_{sid}_{ts}.json"
            path = str(REPORTS_DIR / filename)

        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)

        logger.info(f"Report saved to {path}", module="ReportEngine")
        return path

    # ──────────────────────────────────────────
    # Human-readable text
    # ──────────────────────────────────────────

    def format_report_text(self, report: dict) -> str:
        """
        Convert a report dict to a human-readable plain text string.
        """
        lines: list[str] = []
        rtype = report.get("report_type", "report").upper()
        lines.append(f"{'=' * 60}")
        lines.append(f"  Android Recovery Solutions — {rtype} REPORT")
        lines.append(f"{'=' * 60}")

        def kv(key: str, value: object) -> str:
            return f"  {key:<30} {value}"

        for key, value in report.items():
            if key in ("records", "category_counts", "category_sizes_bytes",
                       "category_breakdown", "size_breakdown"):
                lines.append(f"\n  {key.upper().replace('_', ' ')}:")
                if isinstance(value, dict):
                    for k, v in value.items():
                        lines.append(f"    {k:<28} {v}")
                elif isinstance(value, list):
                    for item in value[:20]:  # limit
                        lines.append(f"    {item}")
            elif key == "recommendations":
                lines.append("\n  RECOMMENDATIONS:")
                for rec in (value if isinstance(value, list) else []):
                    lines.append(f"    • {rec}")
            else:
                lines.append(kv(key.replace("_", " ").title(), value))

        lines.append(f"\n{'=' * 60}\n")
        return "\n".join(lines)
