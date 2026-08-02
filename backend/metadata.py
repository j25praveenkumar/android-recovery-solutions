"""
metadata.py — Metadata extraction engine.
Uses adb shell stat for timestamps/size; Pillow/OpenCV for media metadata.
"""

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from adb_manager import ADBManager
from logger import get_logger

logger = get_logger()

TEMP_DIR = Path(__file__).parent / "temp"


@dataclass
class FileMetadata:
    """Metadata record for a single file."""

    path: str
    size: int = 0
    created: str = ""
    modified: str = ""
    accessed: str = ""
    mime_type: str = ""
    # Image/video
    width: int = 0
    height: int = 0
    dimensions: str = ""   # "WxH"
    duration: float = 0.0  # seconds (video/audio)
    # Camera EXIF
    camera_make: str = ""
    camera_model: str = ""
    gps_lat: Optional[float] = None
    gps_lon: Optional[float] = None
    exif_date: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "size": self.size,
            "created": self.created,
            "modified": self.modified,
            "accessed": self.accessed,
            "mime_type": self.mime_type,
            "width": self.width,
            "height": self.height,
            "dimensions": self.dimensions,
            "duration": self.duration,
            "camera_make": self.camera_make,
            "camera_model": self.camera_model,
            "gps_lat": self.gps_lat,
            "gps_lon": self.gps_lon,
            "exif_date": self.exif_date,
            "error": self.error,
        }


# MIME type mapping by extension
MIME_MAP: dict[str, str] = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "gif": "image/gif", "bmp": "image/bmp", "webp": "image/webp",
    "heic": "image/heic", "heif": "image/heif", "tiff": "image/tiff",
    "mp4": "video/mp4", "mkv": "video/x-matroska", "avi": "video/x-msvideo",
    "mov": "video/quicktime", "3gp": "video/3gpp", "webm": "video/webm",
    "mp3": "audio/mpeg", "aac": "audio/aac", "flac": "audio/flac",
    "wav": "audio/wav", "ogg": "audio/ogg", "m4a": "audio/mp4",
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "zip": "application/zip",
    "apk": "application/vnd.android.package-archive",
    "txt": "text/plain",
}

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "bmp", "webp", "heic", "tiff"}
VIDEO_EXTENSIONS = {"mp4", "mkv", "avi", "mov", "3gp", "webm", "m4v"}


class MetadataEngine:
    """
    Extracts file metadata.
    Uses `adb shell stat` for basic file info and optionally pulls media
    files locally for Pillow/OpenCV EXIF extraction.
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None
        TEMP_DIR.mkdir(parents=True, exist_ok=True)

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────

    async def extract_metadata(self, serial: str, file_path: str) -> FileMetadata:
        """
        Extract metadata for a single remote file.
        Runs `stat` via adb shell; for images/videos, pulls file and reads EXIF.
        """
        meta = FileMetadata(path=file_path)
        adb = await self._get_adb()

        # Basic stat
        await self._fill_stat(adb, serial, file_path, meta)

        # MIME type from extension
        ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else ""
        meta.mime_type = MIME_MAP.get(ext, "application/octet-stream")

        # Media metadata (pull to temp, read locally)
        if ext in IMAGE_EXTENSIONS:
            await self._extract_image_metadata(adb, serial, file_path, ext, meta)
        elif ext in VIDEO_EXTENSIONS:
            await self._extract_video_metadata(adb, serial, file_path, ext, meta)

        return meta

    async def batch_extract(
        self, serial: str, paths: list[str]
    ) -> list[FileMetadata]:
        """
        Extract metadata for a list of remote paths.
        Processes them in parallel batches of 10.
        """
        import asyncio
        BATCH = 10
        results: list[FileMetadata] = []
        for i in range(0, len(paths), BATCH):
            batch = paths[i: i + BATCH]
            batch_results = await asyncio.gather(
                *[self.extract_metadata(serial, p) for p in batch],
                return_exceptions=True,
            )
            for path, res in zip(batch, batch_results):
                if isinstance(res, Exception):
                    err_meta = FileMetadata(path=path, error=str(res))
                    results.append(err_meta)
                else:
                    results.append(res)  # type: ignore[arg-type]
        return results

    # ──────────────────────────────────────────
    # Private helpers
    # ──────────────────────────────────────────

    async def _fill_stat(
        self, adb: ADBManager, serial: str, file_path: str, meta: FileMetadata
    ) -> None:
        """Populate size, modified, created, accessed from adb shell stat."""
        try:
            output = await adb.run_shell(
                serial,
                f"stat -c '%s|%y|%z|%x' \"{file_path}\" 2>/dev/null",
            )
            if output and "|" in output:
                parts = output.strip().split("|")
                if len(parts) >= 4:
                    try:
                        meta.size = int(parts[0])
                    except ValueError:
                        pass
                    meta.modified = parts[1].strip()
                    meta.created = parts[2].strip()
                    meta.accessed = parts[3].strip()
        except Exception as exc:
            meta.error = str(exc)
            logger.warning(f"stat failed for {file_path}: {exc}", module="MetadataEngine")

    async def _extract_image_metadata(
        self, adb: ADBManager, serial: str,
        remote_path: str, ext: str, meta: FileMetadata
    ) -> None:
        """Pull image to temp dir, extract EXIF with Pillow."""
        local_path = TEMP_DIR / f"meta_tmp.{ext}"
        try:
            ok = await adb.pull_file(serial, remote_path, str(local_path))
            if not ok or not local_path.exists():
                return

            from PIL import Image
            from PIL.ExifTags import TAGS, GPSTAGS

            with Image.open(str(local_path)) as img:
                meta.width, meta.height = img.size
                meta.dimensions = f"{img.width}x{img.height}"

                exif_data = img._getexif()  # type: ignore[attr-defined]
                if exif_data:
                    for tag_id, value in exif_data.items():
                        tag = TAGS.get(tag_id, tag_id)
                        if tag == "Make":
                            meta.camera_make = str(value)
                        elif tag == "Model":
                            meta.camera_model = str(value)
                        elif tag == "DateTimeOriginal":
                            meta.exif_date = str(value)
                        elif tag == "GPSInfo":
                            try:
                                gps = {}
                                for k, v in value.items():
                                    gps[GPSTAGS.get(k, k)] = v
                                meta.gps_lat = self._dms_to_decimal(
                                    gps.get("GPSLatitude"),
                                    gps.get("GPSLatitudeRef", "N"),
                                )
                                meta.gps_lon = self._dms_to_decimal(
                                    gps.get("GPSLongitude"),
                                    gps.get("GPSLongitudeRef", "E"),
                                )
                            except Exception:
                                pass
        except Exception as exc:
            logger.warning(
                f"Image metadata extraction failed for {remote_path}: {exc}",
                module="MetadataEngine",
            )
        finally:
            if local_path.exists():
                local_path.unlink(missing_ok=True)

    async def _extract_video_metadata(
        self, adb: ADBManager, serial: str,
        remote_path: str, ext: str, meta: FileMetadata
    ) -> None:
        """Pull video to temp dir, extract duration/dimensions with OpenCV."""
        local_path = TEMP_DIR / f"meta_tmp_vid.{ext}"
        try:
            ok = await adb.pull_file(serial, remote_path, str(local_path))
            if not ok or not local_path.exists():
                return

            import cv2
            cap = cv2.VideoCapture(str(local_path))
            if cap.isOpened():
                meta.width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                meta.height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                if meta.width and meta.height:
                    meta.dimensions = f"{meta.width}x{meta.height}"
                fps = cap.get(cv2.CAP_PROP_FPS)
                frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                if fps and frame_count:
                    meta.duration = round(frame_count / fps, 2)
            cap.release()
        except Exception as exc:
            logger.warning(
                f"Video metadata extraction failed for {remote_path}: {exc}",
                module="MetadataEngine",
            )
        finally:
            if local_path.exists():
                local_path.unlink(missing_ok=True)

    @staticmethod
    def _dms_to_decimal(
        dms: Optional[tuple], ref: str
    ) -> Optional[float]:
        """Convert DMS tuple to decimal degrees."""
        if dms is None:
            return None
        try:
            degrees = float(dms[0])
            minutes = float(dms[1])
            seconds = float(dms[2])
            decimal = degrees + minutes / 60 + seconds / 3600
            if ref in ("S", "W"):
                decimal = -decimal
            return round(decimal, 7)
        except Exception:
            return None
