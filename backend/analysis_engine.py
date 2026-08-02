"""
analysis_engine.py — Intelligent, fully offline rule-based analysis engine.
Calculates recovery scores, detects duplicates, and generates recommendations.
"""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Optional

from logger import get_logger
from storage_engine import StorageInfo

logger = get_logger()


# ──────────────────────────────────────────────────────────────────────────────
# Data classes
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class FileInfo:
    """
    Minimal file descriptor consumed by the analysis engine.
    Populated from the files DB table or scanner output.
    """

    id: int
    path: str
    name: str
    size: int
    file_type: str = ""
    category: str = ""
    sha256: str = ""
    valid_header: bool = False
    metadata_available: bool = False
    overwritten: bool = False
    truncated: bool = False


@dataclass
class DuplicateGroup:
    """A group of files that share the same SHA-256 hash."""

    sha256: str
    files: list[FileInfo] = field(default_factory=list)

    @property
    def wasted_bytes(self) -> int:
        if not self.files:
            return 0
        size = self.files[0].size
        return size * (len(self.files) - 1)


@dataclass
class StorageHealthReport:
    """Health assessment of device storage."""

    health_score: int = 0                    # 0-100
    junk_size: int = 0                       # bytes
    large_files: list[str] = field(default_factory=list)
    duplicate_size: int = 0                  # bytes
    fragmentation_estimate: float = 0.0     # 0.0-1.0
    notes: list[str] = field(default_factory=list)


@dataclass
class AnalysisReport:
    """Complete analysis report for a scan session."""

    session_id: int
    device_serial: str
    total_files: int = 0
    total_storage: int = 0
    used_storage: int = 0
    free_storage: int = 0
    junk_size: int = 0
    duplicate_count: int = 0
    duplicate_wasted_bytes: int = 0
    large_file_count: int = 0
    category_breakdown: dict[str, int] = field(default_factory=dict)  # category -> count
    size_breakdown: dict[str, int] = field(default_factory=dict)       # category -> bytes
    health_score: int = 0
    recommendations: list[str] = field(default_factory=list)
    duplicate_groups: list[DuplicateGroup] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "device_serial": self.device_serial,
            "total_files": self.total_files,
            "total_storage": self.total_storage,
            "used_storage": self.used_storage,
            "free_storage": self.free_storage,
            "junk_size": self.junk_size,
            "duplicate_count": self.duplicate_count,
            "duplicate_wasted_bytes": self.duplicate_wasted_bytes,
            "large_file_count": self.large_file_count,
            "category_breakdown": self.category_breakdown,
            "size_breakdown": self.size_breakdown,
            "health_score": self.health_score,
            "recommendations": self.recommendations,
        }


# ──────────────────────────────────────────────────────────────────────────────
# Engine
# ──────────────────────────────────────────────────────────────────────────────

LARGE_FILE_THRESHOLD = 50 * 1024 * 1024   # 50 MB
JUNK_EXTENSIONS = {
    "tmp", "temp", "bak", "log", "cache", "crdownload", "part",
    "ds_store", "thumbs.db", ".nomedia",
}


class IntelligentAnalysisEngine:
    """
    Offline rule-based analysis engine.
    No ML, no cloud calls — all logic runs locally.
    """

    # ──────────────────────────────────────────
    # Recovery score
    # ──────────────────────────────────────────

    def calculate_recovery_score(self, file_info: FileInfo) -> tuple[int, str]:
        """
        Calculate a 0-100 recovery score and a rating string.

        Scoring:
          +40  valid file header (magic bytes match extension)
          +20  file size > 0 and stat agrees
          +20  metadata available
          +20  not flagged as overwritten or truncated
        """
        score = 0

        if file_info.valid_header:
            score += 40

        if file_info.size and file_info.size > 0:
            score += 20

        if file_info.metadata_available:
            score += 20

        if not file_info.overwritten and not file_info.truncated:
            score += 20

        rating = self._score_to_rating(score)
        return score, rating

    @staticmethod
    def _score_to_rating(score: int) -> str:
        if score >= 90:
            return "Excellent"
        elif score >= 70:
            return "Good"
        elif score >= 40:
            return "Partial"
        else:
            return "Poor"

    # ──────────────────────────────────────────
    # Duplicate detection
    # ──────────────────────────────────────────

    def detect_duplicates(self, files: list[FileInfo]) -> list[DuplicateGroup]:
        """
        Group files by SHA-256 hash.
        Files with empty/missing hashes are excluded.
        Returns only groups with 2+ members.
        """
        groups: dict[str, DuplicateGroup] = {}
        for f in files:
            if not f.sha256:
                continue
            if f.sha256 not in groups:
                groups[f.sha256] = DuplicateGroup(sha256=f.sha256)
            groups[f.sha256].files.append(f)

        duplicates = [g for g in groups.values() if len(g.files) >= 2]
        logger.info(
            f"Duplicate detection: {len(duplicates)} groups found",
            module="AnalysisEngine",
        )
        return duplicates

    # ──────────────────────────────────────────
    # Storage health
    # ──────────────────────────────────────────

    def analyze_storage_health(
        self, storage_info: StorageInfo, files: list[FileInfo]
    ) -> StorageHealthReport:
        """
        Compute a StorageHealthReport from storage stats and file list.

        health_score components:
          - Free space ratio     (0-40 pts)
          - Junk file ratio      (0-20 pts, inverse)
          - Duplicate ratio      (0-20 pts, inverse)
          - Large file presence  (0-20 pts, inverse)
        """
        report = StorageHealthReport()

        total = storage_info.total or 1
        free = storage_info.free
        used = storage_info.used

        # Free space score
        free_ratio = free / total
        free_score = int(free_ratio * 40)

        # Junk files
        junk_files = [
            f for f in files
            if any(f.name.lower().endswith(ext) for ext in JUNK_EXTENSIONS)
        ]
        junk_size = sum(f.size for f in junk_files)
        report.junk_size = junk_size
        junk_ratio = junk_size / (used or 1)
        junk_score = max(0, 20 - int(junk_ratio * 200))

        # Duplicates
        dup_groups = self.detect_duplicates(files)
        dup_wasted = sum(g.wasted_bytes for g in dup_groups)
        dup_ratio = dup_wasted / (used or 1)
        dup_score = max(0, 20 - int(dup_ratio * 200))

        # Large files (> 50 MB)
        large_files = [f for f in files if f.size >= LARGE_FILE_THRESHOLD]
        report.large_files = [f.path for f in large_files]
        large_score = max(0, 20 - len(large_files) * 2)

        report.health_score = min(100, free_score + junk_score + dup_score + large_score)
        report.duplicate_size = dup_wasted

        # Fragmentation estimate (heuristic: percentage of used space in small files)
        small_files = [f for f in files if 0 < f.size < 4096]
        small_total = sum(f.size for f in small_files)
        report.fragmentation_estimate = round(small_total / (used or 1), 4)

        if free_ratio < 0.1:
            report.notes.append("Storage is almost full (< 10% free).")
        if junk_size > 100 * 1024 * 1024:
            report.notes.append(
                f"Found {junk_size // (1024*1024)} MB of junk/temp files."
            )
        if len(dup_groups) > 10:
            report.notes.append(
                f"{len(dup_groups)} duplicate groups detected — "
                f"{dup_wasted // (1024*1024)} MB wasted."
            )

        return report

    # ──────────────────────────────────────────
    # Recommendations
    # ──────────────────────────────────────────

    def generate_recommendations(
        self,
        files: list[FileInfo],
        storage_health: StorageHealthReport,
    ) -> list[str]:
        """
        Generate a list of actionable recommendation strings.
        Fully rule-based, no network calls.
        """
        recs: list[str] = []

        if storage_health.health_score < 40:
            recs.append(
                "Device storage is in poor health. Consider freeing up space immediately."
            )

        if storage_health.junk_size > 50 * 1024 * 1024:
            mb = storage_health.junk_size // (1024 * 1024)
            recs.append(
                f"Remove {mb} MB of junk and temporary files to improve performance."
            )

        if storage_health.duplicate_size > 100 * 1024 * 1024:
            mb = storage_health.duplicate_size // (1024 * 1024)
            recs.append(
                f"Delete duplicate files to recover {mb} MB of storage space."
            )

        if len(storage_health.large_files) > 5:
            recs.append(
                f"{len(storage_health.large_files)} large files (> 50 MB) found. "
                "Consider moving them to external storage or cloud backup."
            )

        # Category-specific tips
        video_size = sum(f.size for f in files if f.category == "Videos")
        if video_size > 1024 * 1024 * 1024:  # > 1 GB
            gb = round(video_size / (1024 ** 3), 1)
            recs.append(
                f"Videos occupy {gb} GB. Compress or archive them to free space."
            )

        if not recs:
            recs.append("Storage looks healthy. Keep regular backups.")

        return recs

    # ──────────────────────────────────────────
    # Full session analysis
    # ──────────────────────────────────────────

    def analyze_session(
        self,
        session_id: int,
        device_serial: str,
        files: list[FileInfo],
        storage_info: StorageInfo,
    ) -> AnalysisReport:
        """
        Run all analysis functions and return a complete AnalysisReport.
        """
        report = AnalysisReport(
            session_id=session_id,
            device_serial=device_serial,
            total_files=len(files),
            total_storage=storage_info.total,
            used_storage=storage_info.used,
            free_storage=storage_info.free,
        )

        # Category breakdown
        for f in files:
            cat = f.category or "Other"
            report.category_breakdown[cat] = report.category_breakdown.get(cat, 0) + 1
            report.size_breakdown[cat] = report.size_breakdown.get(cat, 0) + f.size

        # Score every file
        for f in files:
            score, rating = self.calculate_recovery_score(f)
            f_score = score  # (store back if needed by caller)

        # Storage health
        health = self.analyze_storage_health(storage_info, files)
        report.health_score = health.health_score
        report.junk_size = health.junk_size
        report.large_file_count = len(health.large_files)

        # Duplicates
        dup_groups = self.detect_duplicates(files)
        report.duplicate_groups = dup_groups
        report.duplicate_count = sum(len(g.files) - 1 for g in dup_groups)
        report.duplicate_wasted_bytes = sum(g.wasted_bytes for g in dup_groups)

        # Recommendations
        report.recommendations = self.generate_recommendations(files, health)

        logger.info(
            f"Analysis complete for session {session_id}: "
            f"{len(files)} files, health={health.health_score}",
            module="AnalysisEngine",
        )
        return report
